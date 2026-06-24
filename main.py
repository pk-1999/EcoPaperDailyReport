import os
import json
import datetime
from modules.fetcher import PaperFetcher
from modules.llm_processor import LLMProcessor
from modules.publisher import BlogPublisher
from modules.database import Database
from modules.cache_manager import PaperCacheManager
from utils.logger import logger
from config.settings import Config

def main():
    logger.info(">>> 启动科研论文日报 Agent 任务")

    try:
        # 初始化公共模块
        processor = LLMProcessor()
        publisher = BlogPublisher()
        db = Database()
        
        # 存储待发布的文章内容 (topic, content)
        pending_posts = []

        for topic, keywords in Config.TOPICS.items():
            logger.info(f"=== 开始处理领域: {topic} ===")
            
            # 1. 缓存管理逻辑
            cache_data = PaperCacheManager.load_cached_papers(topic)
            need_fetch = False
            
            # 检查是否过期
            if PaperCacheManager.is_cache_expired(cache_data):
                logger.info(f"缓存过期或不存在，需要更新。")
                need_fetch = True
            else:
                # 检查近30天论文是否充足 (去重后)
                cached_papers = cache_data.get("papers", [])
                recent_30d = PaperCacheManager.filter_papers_by_days(cached_papers, 30)
                
                # 数据库去重检查
                valid_recent_count = 0
                for p in recent_30d:
                    if not db.paper_exists(p['url']):
                        valid_recent_count += 1
                
                logger.info(f"缓存中近30天未读论文数量: {valid_recent_count}")
                if valid_recent_count < Config.CACHE_MIN_PAPER:
                    logger.info("近30天未读论文不足，触发更新。")
                    need_fetch = True
            
            # 2. 如果需要，执行 Fetch (获取过去90天)
            all_papers = []
            if need_fetch:
                try:
                    # 默认获取过去 90 天
                    fetcher = PaperFetcher(keywords=keywords, days_back=90)
                    all_papers = fetcher.get_all_papers()
                    PaperCacheManager.save_cached_papers(topic, all_papers)
                except Exception as e:
                    logger.error(f"获取论文失败: {e}")
                    # 如果获取失败但有旧缓存，尝试使用旧缓存
                    if cache_data:
                        all_papers = cache_data.get("papers", [])
            else:
                all_papers = cache_data.get("papers", [])

            if not all_papers:
                logger.warning(f"领域 {topic} 无可用论文数据，跳过。")
                continue

            # 3. 分段筛选与生成
            # 策略：先看30天，不够看60天，再不够看90天
            time_windows = [30, 60, 90]
            summary_content = None
            
            for days in time_windows:
                logger.info(f"尝试筛选近 {days} 天的文献...")
                
                # 3.1 按时间过滤
                candidates = PaperCacheManager.filter_papers_by_days(all_papers, days)
                if not candidates:
                    continue

                # 3.2 LLM 筛选与排序 (processor.filter_papers 内部会做数据库去重)
                ranked_papers = processor.filter_papers(candidates, topic=topic)
                
                # === 缓存清理机制 ===
                # 1. 标记无关文献 (在 candidates 中但不在 ranked_papers 中)
                candidate_urls = {p['url'] for p in candidates}
                ranked_urls = {p['url'] for p in ranked_papers}
                irrelevant_urls = candidate_urls - ranked_urls
                
                # 2. 标记当日文献 (非 DEBUG 模式下)
                today_urls = set()
                if not Config.DEBUG:
                    today_str = datetime.datetime.now().strftime("%Y-%m-%d")
                    for p in candidates:
                        if p.get('date') == today_str:
                            today_urls.add(p['url'])
                
                # 执行移除
                urls_to_remove = irrelevant_urls | today_urls
                if urls_to_remove:
                    PaperCacheManager.remove_papers(topic, urls_to_remove)
                # ===================
                
                # 3.3 检查数量是否足够
                if len(ranked_papers) >= Config.CACHE_MIN_PAPER:
                    logger.info(f"近 {days} 天高质量文献充足 ({len(ranked_papers)} 篇)，开始生成日报。")
                    summary_content = processor.generate_report(ranked_papers, topic=topic)
                    break
                else:
                    logger.info(f"近 {days} 天高质量文献不足 ({len(ranked_papers)} < {Config.CACHE_MIN_PAPER})，扩大范围...")
            
            if not summary_content:
                logger.warning(f"领域 {topic} 经过多轮筛选仍无足够高质量内容，跳过。")
                continue

            # 4. 暂存发布内容
            try:
                # 记录摘要内容为本地临时文件
                with open(f"latest_summary_{topic}.md", "w", encoding="utf-8") as f:
                    f.write(summary_content)

                pending_posts.append((topic, summary_content))
            
            except Exception as e:
                logger.error(f"准备发布内容时发生错误: {e}")
                continue
        
        # 5. 统一执行 Git 发布流程 (Act - Commit & Push)
        if Config.DEBUG:
            logger.info("调试模式开启，跳过博客发布步骤。")
        elif not Config.BLOG_PUBLISH_ENABLED:
            logger.info("博客发布功能未启用，跳过发布步骤。")
        elif pending_posts:
            logger.info(f"所有领域处理完成，准备发布 {len(pending_posts)} 篇文章...")
            try:
                # 5.1 Pull 最新代码
                publisher.git_pull()
                
                # 5.2 写入所有文件
                generated_files = []
                for topic, content in pending_posts:
                    file_path = publisher.save_post(content, topic=topic)
                    generated_files.append(file_path)
                
                # 5.3 统一 Push
                publisher.git_push(generated_files)
                
            except Exception as e:
                logger.error(f"Git 批量发布失败: {e}")
        else:
            logger.info("今日无任何内容需要发布。")

        logger.info(">>> 所有领域任务完成")

    except Exception as e:
        logger.error(f"任务执行过程中发生未捕获异常: {e}")


if __name__ == "__main__":
    main()