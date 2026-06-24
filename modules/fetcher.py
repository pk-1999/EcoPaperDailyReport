import time
import datetime
import random
from datetime import timedelta
import json
import requests
import arxiv
from openai import OpenAI
from config.settings import Config
from utils.logger import logger

class PaperFetcher:
    def __init__(self, keywords=None, days_back=90):
        self.keywords = keywords
        self.days_back = days_back
        self.start_date = datetime.datetime.now() - timedelta(days=self.days_back)
        # 初始化一个轻量级的 LLM 客户端用于数据清洗
        self.llm_client = OpenAI(
            base_url=Config.LLM_BASE_URL,
            api_key=Config.LLM_API_KEY
        )

    def _generate_search_combinations(self, num_combinations=3):
        """
        生成搜索组合 (Sub-topic + Method) - 不再包含 Subject
        """
        if isinstance(self.keywords, list):
            return [self.keywords]
        
        if isinstance(self.keywords, dict):
            # subjects = self.keywords.get("subjects", []) # 不再使用
            sub_topics = self.keywords.get("sub_topics", [])
            methods = self.keywords.get("methods", [])
            
            combinations = []
            
            # 确保列表不为空
            if not sub_topics: sub_topics = [""]
            if not methods: methods = [""]

            seen = set()
            attempts = 0
            # 尝试生成 num_combinations 个不重复的组合
            while len(combinations) < num_combinations and attempts < 20:
                attempts += 1
                # s = random.choice(subjects)
                st = random.choice(sub_topics)
                m = random.choice(methods)
                
                # 过滤空字符串
                parts = tuple([p for p in [st, m] if p])
                if not parts: continue
                
                if parts not in seen:
                    seen.add(parts)
                    combinations.append(list(parts))
            
            if not combinations:
                return []
                
            logger.info(f"生成的搜索组合: {combinations}")
            return combinations
        return []

    def _is_recent(self, date_str):
        """检查日期是否在允许的范围内"""
        if not date_str:
            return False
        try:
            # 尝试解析 YYYY-MM-DD
            dt = datetime.datetime.strptime(date_str, "%Y-%m-%d")
            return dt >= self.start_date
        except ValueError:
            return False # 格式不对默认为不符合

    def fetch_google_pse(self):
        """
        Google Programmable Search Engine (PSE) 搜索
        并使用 LLM 清洗数据
        """
        if not Config.GOOGLE_PSE_API_KEY or not Config.GOOGLE_PSE_CX:
            logger.warning("未配置 Google PSE API Key 或 CX，跳过该源。")
            return []

        combinations = self._generate_search_combinations()
        all_raw_results = []
        
        url = "https://www.googleapis.com/customsearch/v1"
        # Google API 'num' 参数最大为 10
        fetch_num = min(Config.FETCH_LIMIT, 10)
        date_restrict = f"d{self.days_back}"

        for combo in combinations:
            logger.info(f"正在 Google PSE 搜索组合: {combo}")
            query = " ".join(combo) + " research paper"
            
            params = {
                "key": Config.GOOGLE_PSE_API_KEY,
                "cx": Config.GOOGLE_PSE_CX,
                "q": query,
                "num": fetch_num, 
                "dateRestrict": date_restrict, 
            }

            try:
                resp = requests.get(url, params=params, timeout=15)
                if resp.status_code == 200:
                    data = resp.json()
                    items = data.get('items', [])
                    for item in items:
                        all_raw_results.append({
                            "title": item.get('title'),
                            "link": item.get('link'),
                            "snippet": item.get('snippet'),
                            "pagemap": item.get('pagemap', {}) 
                        })
                else:
                    logger.warning(f"Google PSE 请求失败: {resp.status_code} - {resp.text}")
            except Exception as e:
                logger.error(f"Google PSE 搜索异常: {e}")
            
            time.sleep(0.5)

        if not all_raw_results:
            return []
            
        # 去重
        unique_results = {}
        for r in all_raw_results:
            if r['link'] not in unique_results:
                unique_results[r['link']] = r
        raw_results = list(unique_results.values())

        # 使用 LLM 清洗和格式化数据
        logger.info(f"正在使用 LLM 清洗 {len(raw_results)} 条 Google 搜索结果...")
        current_date = datetime.datetime.now().strftime("%Y-%m-%d")

        prompt = f"""
        你是一个科研数据清洗助手。请处理以下来自 Google 搜索的原始 JSON 数据。

        任务：
        1. 识别其中真正的学术论文、研究报告或有价值的科学文章。
        2. 剔除广告、纯新闻报道、非学术博客等无关内容。
        3. 提取或推断以下字段：title, url, keywords, abstract (从 snippet 中提取), authors (如果能找到), date (格式 YYYY-MM-DD, 如果找不到默认为{current_date}).
        4. **重要**：对于来源不明或非正规学术出版物的文章，请在 verification_status 字段中标记 "unverified"，否则标记 "verified"。
        
        原始数据：
        {json.dumps(raw_results, ensure_ascii=False)}
        
        请返回一个标准的 JSON 列表，格式如下：
        [
            {{
                "source": "GoogleWeb",
                "title": "...",
                "url": "...",
                "keywords": "...",
                "abstract": "...",
                "authors": "...",
                "date": "...",
                "verification_status": "verified/unverified"
            }}
        ]
        只返回 JSON，不要包含 Markdown 标记。
        """

        try:
            response = self.llm_client.chat.completions.create(
                model=Config.LLM_MODEL_NAME,
                messages=[
                    {"role": "system", "content": "你是一个严格的数据清洗专家，只输出 JSON。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
            )
            content = response.choices[0].message.content.strip()
            
            # 清理 Markdown
            if content.startswith("```"):
                content = content.split("\n", 1)[1]
            if content.endswith("```"):
                content = content.rsplit("\n", 1)[0]
            content = content.replace("```json", "").replace("```", "").strip()

            cleaned_papers = json.loads(content)
            logger.info(f"Google PSE 数据清洗完成，保留 {len(cleaned_papers)} 篇。")
            return cleaned_papers

        except Exception as e:
            logger.error(f"LLM 清洗 Google 数据失败: {e}")
            return []

    def fetch_semantic_scholar(self):
        """
        Semantic Scholar API 搜索
        文档: https://api.semanticscholar.org/api-docs/graph#tag/Paper-Search/operation/get_graph_get_paper_search
        """
        combinations = self._generate_search_combinations()
        all_papers = []
        
        url = "https://api.semanticscholar.org/graph/v1/paper/search"
        
        for combo in combinations:
            logger.info(f"正在 Semantic Scholar 搜索组合: {combo}")
            query = " ".join(combo)
            
            params = {
                "query": query,
                "limit": Config.FETCH_LIMIT,
                "year": f"{self.start_date.year}-",  # 限制年份
                "fields": "title,url,abstract,authors,publicationDate,venue",
                "sort": "publicationDate:desc"  # 强制按发布日期降序排序，确保获取最新文献
            }
            
            try:
                # 速率限制保护：Semantic Scholar 建议 < 1 RPS (无 Key)
                time.sleep(1.1) 
                
                headers = {'User-Agent': 'ResearchPaperBot/1.0'}
                # 如果有 API Key，可以在这里添加
                if not Config.SEMANTIC_SCHOLAR_API_KEY:
                    logger.warning("未配置 Semantic Scholar API Key，使用无 Key 访问可能受限。")
                else:
                    headers['x-api-key'] = Config.SEMANTIC_SCHOLAR_API_KEY 

                resp = requests.get(url, params=params, headers=headers, timeout=15)
                
                if resp.status_code == 200:
                    data = resp.json()
                    for item in data.get('data', []):
                        # 过滤掉没有摘要或日期的
                        if not item.get('abstract') or not item.get('publicationDate'):
                            continue
                        
                        # 严格的时间过滤
                        if not self._is_recent(item.get('publicationDate')):
                            continue

                        all_papers.append({
                            "source": "Semantic Scholar",
                            "title": item.get('title'),
                            "url": item.get('url') or f"https://www.semanticscholar.org/paper/{item.get('paperId')}",
                            "keywords": item.get('venue') or "None",
                            "abstract": item.get('abstract').replace("\n", " "),
                            "authors": ", ".join([a['name'] for a in item.get('authors', [])]),
                            "date": item.get('publicationDate')
                        })
                elif resp.status_code == 429:
                    logger.warning("Semantic Scholar API 速率限制 (429)。")
                else:
                    logger.warning(f"Semantic Scholar API 请求失败: {resp.status_code} - {resp.text}")
                    
            except Exception as e:
                logger.error(f"Semantic Scholar 搜索异常: {e}")

        # 去重
        unique_papers = {}
        for p in all_papers:
            if p['url'] not in unique_papers:
                unique_papers[p['url']] = p
        
        papers = list(unique_papers.values())
        logger.info(f"Semantic Scholar 检索完成，找到 {len(papers)} 篇。")
        return papers


    def fetch_arxiv(self):
        """获取 ArXiv 论文"""
        combinations = self._generate_search_combinations()
        all_papers = []
        client = arxiv.Client()

        for combo in combinations:
            logger.info(f"正在 ArXiv 搜索组合: {combo}")
            
            # 构建查询: AND 连接
            # 注意：k 已经是包含 OR 的字符串，如 '("A" OR "B")'，不要再加引号
            parts = [f'all:{k}' for k in combo]
            query = " AND ".join(parts)
            
            search = arxiv.Search(
                query=query,
                max_results=Config.FETCH_LIMIT,
                sort_by=arxiv.SortCriterion.SubmittedDate
            )

            try:
                for r in client.results(search):
                    # 时间过滤
                    pub_date = r.published.replace(tzinfo=None)
                    if pub_date < self.start_date:
                        continue

                    all_papers.append({
                        "source": "ArXiv",
                        "title": r.title,
                        "url": r.entry_id,
                        "keywords": ", ".join(r.categories),
                        "abstract": r.summary.replace("\n", " "), # 清洗换行符
                        "authors": ", ".join([a.name for a in r.authors]),
                        "date": r.published.strftime("%Y-%m-%d")
                    })
            except Exception as e:
                logger.error(f"ArXiv 搜索异常: {e}")
        
        # 去重
        unique_papers = {}
        for p in all_papers:
            if p['url'] not in unique_papers:
                unique_papers[p['url']] = p
        
        papers = list(unique_papers.values())
        logger.info(f"ArXiv 检索完成，找到 {len(papers)} 篇。")
        return papers
    
    def fetch_elsevier(self):
        """
        Elsevier Scopus API 搜索
        使用 Scopus Search API 获取列表，再用 Abstract Retrieval API 获取详情
        """
        if not Config.ELSEVIER_API_KEY:
            logger.warning("未配置 Elsevier API Key，跳过该源。")
            return []
        
        combinations = self._generate_search_combinations()
        all_papers = []
        
        headers = {
            "X-ELS-APIKey": Config.ELSEVIER_API_KEY,
            "Accept": "application/json"
        }
        
        base_url = "https://api.elsevier.com/content/search/scopus"

        for combo in combinations:
            logger.info(f"正在 Elsevier (Scopus) 搜索组合: {combo}")
            
            # 构造查询: TITLE-ABS-KEY(sub_topic AND method)
            combined_keywords = " AND ".join(combo)
            query = f"TITLE-ABS-KEY({combined_keywords}) AND PUBYEAR > {self.start_date.year - 1}"
            
            params = {
                "query": query,
                "count": Config.FETCH_LIMIT,
                "view": "STANDARD", 
                "sort": "-coverDate"
            }

            try:
                logger.info(f"执行 Scopus 搜索: {query}")
                resp = requests.get(base_url, headers=headers, params=params, timeout=15)
                
                if resp.status_code != 200:
                    logger.warning(f"Elsevier Search API 请求失败: {resp.status_code} - {resp.text}")
                    continue
                    
                search_results = resp.json().get("search-results", {}).get("entry", [])
                if not search_results:
                    logger.info("Elsevier 未找到相关结果。")
                    continue

                logger.info(f"找到 {len(search_results)} 条线索，开始获取详情...")

                for entry in search_results:
                    scopus_id = entry.get("dc:identifier")
                    if not scopus_id:
                        continue
                    
                    # 检查日期 (coverDate)
                    cover_date = entry.get("prism:coverDate")
                    if not self._is_recent(cover_date):
                        continue

                    # 获取详情
                    details = self._get_elsevier_details(scopus_id, headers)
                    if details:
                        all_papers.append(details)
                    
                    # 速率限制
                    time.sleep(0.5)

            except Exception as e:
                logger.error(f"Elsevier 搜索过程异常: {e}")

        # 去重
        unique_papers = {}
        for p in all_papers:
            if p['url'] not in unique_papers:
                unique_papers[p['url']] = p
        
        papers = list(unique_papers.values())
        logger.info(f"Elsevier 检索完成，有效获取 {len(papers)} 篇。")
        return papers

    def _get_elsevier_details(self, scopus_id, headers):
        """
        根据 Scopus ID 获取论文详情
        """
        clean_id = scopus_id.split(":")[-1]
        url = f"https://api.elsevier.com/content/abstract/scopus_id/{clean_id}"
        params = {"view": "FULL"}
        
        try:
            resp = requests.get(url, headers=headers, params=params, timeout=10)
            if resp.status_code != 200:
                logger.warning(f"无法获取 ID {clean_id} 的详情 (Status: {resp.status_code})")
                return None
            
            data = resp.json()
            abs_resp = data.get("abstracts-retrieval-response", {})
            core_data = abs_resp.get("coredata", {})
            
            # 1. Title
            title = core_data.get("dc:title", "").strip()
            
            # 2. URL
            scopus_link = next((link['@href'] for link in core_data.get('link', []) if link.get('@ref') == 'scopus'), None)
            if not scopus_link:
                scopus_link = f"https://www.scopus.com/inward/record.uri?partnerID=HzOxMe3b&scp={clean_id}"

            # 3. Authors
            author_group = abs_resp.get("authors", {}).get("author", [])
            if isinstance(author_group, dict):
                author_group = [author_group]
            
            author_names = []
            for au in author_group:
                name = f"{au.get('ce:given-name', '')} {au.get('ce:surname', '')}".strip()
                if name:
                    author_names.append(name)
            authors_str = ", ".join(author_names)

            # 4. Keywords
            keywords_data = abs_resp.get("authkeywords", {}).get("author-keyword", [])
            if isinstance(keywords_data, dict):
                keywords_data = [keywords_data]
            keywords_list = [k.get("$", "") for k in keywords_data if "$" in k]
            keywords_str = "; ".join(keywords_list)

            # 5. Abstract
            abstract = core_data.get("dc:description", "")
            
            # 6. Date
            date = core_data.get("prism:coverDate", "")

            return {
                "source": "Elsevier",
                "title": title,
                "url": scopus_link,
                "keywords": keywords_str if keywords_str else "None",
                "abstract": abstract if abstract else "No abstract available",
                "authors": authors_str,
                "date": date
            }

        except Exception as e:
            logger.warning(f"解析 Elsevier 详情异常 ({clean_id}): {e}")
            return None

    def get_all_papers(self):
        """聚合所有源的论文"""
        # 串行执行，避免并发导致速率限制问题
        papers = []
        papers.extend(self.fetch_arxiv())
        papers.extend(self.fetch_semantic_scholar())
        papers.extend(self.fetch_elsevier())
        papers.extend(self.fetch_google_pse())
        return papers