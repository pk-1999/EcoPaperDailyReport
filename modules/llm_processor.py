import datetime
import json
from openai import OpenAI
from config.settings import Config
from utils.logger import logger
from modules.database import Database

class LLMProcessor:
    def __init__(self):
        self.client = OpenAI(
            base_url=Config.LLM_BASE_URL,
            api_key=Config.LLM_API_KEY
        )
        self.db = Database()

    def _filter_papers(self, papers, topic="生态水文"):
        """
        使用 LLM 对论文进行预筛选和排序
        剔除无关领域（如医学、纯生物等），并按重要性排序
        """
        if not papers:
            return []
            
        # 1. 数据库查重
        new_papers = []
        for p in papers:
            if not self.db.paper_exists(p['url']):
                new_papers.append(p)
            else:
                logger.info(f"论文已存在数据库中，跳过: {p['title']}")
        
        if not new_papers:
            logger.info("所有论文均已处理过。")
            return []

        papers = new_papers
        logger.info(f"正在使用 LLM 对 {len(papers)} 篇论文进行相关性筛选和排序...")
        
        # 构建精简的论文列表供 LLM 评估
        paper_list_str = ""
        for idx, p in enumerate(papers):
            # 截取摘要前5000字符以节省 Token
            abstract_preview = p['abstract'][:5000] + "..." if len(p['abstract']) > 5000 else p['abstract']
            paper_list_str += f"""
            ID: {idx}
            Title: {p['title']}
            Source: {p['source']}
            Keywords: {p.get('keywords', 'None')}
            Abstract: {abstract_preview}
            -------------------
            """
            
        filter_prompt = f"""
        你是一个{topic}领域的资深科研助手。请仔细阅读以下论文的元数据，执行以下任务：

        1. **筛选**：判断论文是否属于“{topic}”或密切相关领域。
           - 坚决剔除：医学（如癌症、细胞、基因治疗）、纯计算机视觉、纯高能物理、纯化学工程等，与{topic}无关的论文。
        
        2. **打分**：对相关论文的相关性和重要性进行打分（0-10分，10分最高，需要具有高区分度），如果信息中有核心内容缺失（如Abstract, 标记为unverified），请适当降低其评分。

        请返回一个纯 JSON 格式的列表，列表中的每个元素包含：
        - "id": 对应输入的 ID (整数)
        - "is_relevant": 是否相关 (true/false)
        - "score": 评分 (0-10)
        - "reason": 简短的判断理由

        待评估论文列表：
        {paper_list_str}
        
        注意：只返回 JSON 数据，不要包含 Markdown 标记（如 ```json ... ```），不要包含其他解释性文字。
        """

        try:
            response = self.client.chat.completions.create(
                model=Config.LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个严格的论文筛选器，只输出标准 JSON 格式。"},
                    {"role": "user", "content": filter_prompt}
                ],
                temperature=0.1, # 低温度保证格式稳定
            )
            content = response.choices[0].message.content.strip()
            
            # 清理可能的 Markdown 标记
            if content.startswith("```"):
                content = content.split("\n", 1)[1]
            if content.endswith("```"):
                content = content.rsplit("\n", 1)[0]
            content = content.replace("```json", "").replace("```", "").strip()

            # 解析 JSON
            try:
                evaluations = json.loads(content)
            except json.JSONDecodeError:
                # 尝试提取列表部分
                start = content.find('[')
                end = content.rfind(']') + 1
                if start != -1 and end != -1:
                    evaluations = json.loads(content[start:end])
                else:
                    raise ValueError("无法解析 LLM 返回的 JSON")

            # 兼容性处理：如果返回的是字典包含列表
            if isinstance(evaluations, dict):
                for val in evaluations.values():
                    if isinstance(val, list):
                        evaluations = val
                        break
            
            if not isinstance(evaluations, list):
                logger.warning("筛选结果格式异常，跳过筛选步骤。")
                return papers

            # 根据评估结果过滤和排序
            filtered_papers = []
            paper_map = {i: p for i, p in enumerate(papers)}
            
            # 按分数降序排序评估结果
            sorted_evals = sorted(evaluations, key=lambda x: x.get('score', 0), reverse=True)
            
            for item in sorted_evals:
                p_id = item.get('id')
                if item.get('is_relevant') is True and p_id in paper_map:
                    # 可选：将筛选理由记录下来
                    # paper_map[p_id]['filter_reason'] = item.get('reason')
                    filtered_papers.append(paper_map[p_id])
                elif item.get('is_relevant') is False:
                    logger.info(f"剔除无关论文: [{paper_map[p_id]['source']}] {paper_map[p_id]['title']} (理由: {item.get('reason')})")
            
            if len(filtered_papers) > Config.MAX_PAPERS_FINAL:
                filtered_papers = filtered_papers[:Config.MAX_PAPERS_FINAL]
            logger.info(f"筛选完成：原始 {len(papers)} 篇 -> 高相关 {len(filtered_papers)} 篇")
            return filtered_papers

        except Exception as e:
            logger.error(f"论文筛选步骤发生错误: {e}，将使用原始列表继续。")
            return papers

    def _build_prompt(self, papers, topic="生态水文", historical_context=""):
        paper_text = ""
        for idx, p in enumerate(papers, 1):
            paper_text += f"""
            【第{idx}篇】[{p['source']}]
            题目: {p['title']}
            作者: {p['authors']}
            链接: {p['url']}
            关键词: {p.get('keywords', 'None')}
            摘要: {p['abstract']}
            -----------------------------------
            """
        
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")
        
        history_section = ""
        if historical_context:
            history_section = f"""
            【历史相关论文回顾（用于辅助趋势分析）】
            以下是数据库中检索到的与今日论文相关的历史文献，请在撰写“每日综述”时，结合这些历史信息，分析研究热点或观点的演变趋势：
            {historical_context}
            -----------------------------------
            """

        user_prompt = f"""
        请根据以下 {len(papers)} 篇最新的{topic}领域论文，生成一份 Markdown 格式的日报。
        
        日期: {current_date}
        
        {history_section}

        请严格按照以下 Markdown 模板格式输出每一篇论文（不要包含代码块标记）：

        ## <中文标题：提炼为一句话的核心发现或亮点>

        **英文标题**: <English Title>  

        **关键词**: <Keywords>  

        **核心创新点**:  
        1. <创新点1>；  
        2. <创新点2>；  
        3. <创新点3>。  

        **主要结论**: <主要结论内容>  
        
        [原文链接](<URL>)

        ---

        在所有论文之后，输出每日综述：

        ## 每日综述

        <综述内容>

        **撰写要求**：
        1. **中文标题**：作为二级标题，需高度概括文章核心，吸引阅读。
        2. **核心创新点**：每篇至少3点，重点突出方法创新或理论突破。
        3. **主要结论**：专业、简洁，适合高水平科研人员阅读。
        4. **每日综述**：结合【历史相关论文回顾】（如有），分析研究趋势、方法演进或观点异同。若无明显联系，则聚焦今日论文的共性或对比。
        5. **格式**：严格遵守上述模板，每篇论文后必须有 `---` 分隔线。换行请使用两个空格加回车。

        待处理论文列表：
        {paper_text}
        """
        return user_prompt

    def _extract_summaries(self, markdown_content, papers):
        """
        从 Markdown 中提取每篇论文的总结。
        返回一个字典: {url: summary_text}
        """
        import re
        # 简单的按二级标题切分
        sections = re.split(r'(^|\n)##\s+', markdown_content)
        # sections[0] 是头部，后面是各篇论文
        
        paper_summaries = {}
        
        for section in sections[1:]:
            # 寻找 URL
            found_paper = None
            for p in papers:
                if p['url'] in section:
                    found_paper = p
                    break
            
            if found_paper:
                # 我们把整个 section 作为 summary 存进去，补上被切掉的 ##
                summary_text = "## " + section.strip()
                paper_summaries[found_paper['url']] = summary_text
        
        return paper_summaries

    def filter_papers(self, papers, topic="生态水文"):
        """
        公开的筛选方法，调用内部 _filter_papers
        """
        return self._filter_papers(papers, topic)

    def generate_report(self, relevant_papers, topic="生态水文"):
        """
        根据已筛选的论文生成日报
        """
        if not relevant_papers:
            return None

        # 2. Recall (回忆): 检索历史相关论文
        logger.info("正在检索历史相关论文以辅助分析...")
        historical_context = ""
        seen_urls = set([p['url'] for p in relevant_papers]) # 避免检索到今日的论文
        retrieved_papers = []

        for p in relevant_papers:
            # 使用标题和摘要前200字符作为查询
            query = f"{p['title']} {p['abstract'][:200]}"
            similar = self.db.query_similar_papers(query, n_results=2, where={"topic": topic})
            for sim in similar:
                sim_url = sim['metadata'].get('url')
                if sim_url not in seen_urls:
                    seen_urls.add(sim_url)
                    retrieved_papers.append(sim)
        
        if retrieved_papers:
            logger.info(f"共检索到 {len(retrieved_papers)} 篇历史相关论文。")
            for i, rp in enumerate(retrieved_papers, 1):
                historical_context += f"[{i}] {rp['metadata'].get('title')} (Date: {rp['metadata'].get('date')})\n   摘要片段: {rp['text'][:300]}...\n\n"
        else:
            logger.info("未检索到显著相关的历史论文。")

        logger.info(f"正在发送 {len(relevant_papers)} 篇论文摘要给 Qwen 进行总结...")
        # 3. Think (思考): 传入 historical_context
        prompt = self._build_prompt(relevant_papers, topic=topic, historical_context=historical_context)
        
        try:
            response = self.client.chat.completions.create(
                model=Config.LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": Config.SYSTEM_PROMPT.replace("TOPIC", topic)},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.7,
            )
            content = response.choices[0].message.content
            logger.info("Qwen 总结生成成功。")
            
            # 解析 Markdown 提取单篇总结
            summaries = self._extract_summaries(content, relevant_papers)
            current_date = datetime.datetime.now().strftime("%Y-%m-%d")

            # 将生成的论文存入数据库 (SQL)
            if Config.DEBUG:
                logger.info("调试模式开启，跳过数据库存储步骤。")
            else:
                for p in relevant_papers:
                    # 获取该篇论文的总结，如果没有匹配到，则使用默认值
                    paper_summary = summaries.get(p['url'], "Summary extraction failed. See full report.")
                    self.db.add_paper(p, topic, summary=paper_summary, report_date=current_date)
            
            # 4. Store (存储): 将今日论文存入向量数据库
            if Config.DEBUG:
                logger.info("调试模式开启，跳过向量数据库存储步骤。")
            else:
                self.db.store_embeddings(relevant_papers, topic=topic)
                
            return content
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            raise

    def summarize(self, papers, topic="生态水文"):
        """
        保留此方法以兼容旧代码，但建议直接使用 filter_papers + generate_report
        """
        if not papers:
            return None
        
        # 1. 先进行筛选和排序
        relevant_papers = self.filter_papers(papers, topic=topic)
        
        if not relevant_papers:
            logger.warning("经筛选后无相关论文，跳过总结生成。")
            return None

        return self.generate_report(relevant_papers, topic=topic)