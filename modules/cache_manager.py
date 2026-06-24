import os
import json
import datetime
from config.settings import Config
from utils.logger import logger

class PaperCacheManager:
    @staticmethod
    def get_cache_path(topic):
        os.makedirs(Config.CACHE_DIR, exist_ok=True)
        return os.path.join(Config.CACHE_DIR, f"papers_{topic}.json")

    @staticmethod
    def load_cached_papers(topic):
        cache_path = PaperCacheManager.get_cache_path(topic)
        if not os.path.exists(cache_path):
            return None
        try:
            with open(cache_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data
        except Exception as e:
            logger.error(f"读取缓存失败: {e}")
            return None

    @staticmethod
    def clean_cache(papers):
        """
        清理缓存中的论文：
        1. 移除超过保留期限的论文
        2. 移除无效条目
        3. 去重 (保留最新的)
        """
        if not papers:
            return []
            
        cleaned = []
        seen_urls = set()
        cutoff_date = datetime.datetime.now() - datetime.timedelta(days=Config.CACHE_RETENTION_DAYS)
        
        # 按日期降序排序，确保去重时保留最新的（虽然 URL 相同内容应该一样，但以防万一）
        # 如果没有日期，放到最后
        papers.sort(key=lambda x: x.get('date', '0000-00-00'), reverse=True)

        for p in papers:
            url = p.get('url')
            date_str = p.get('date')
            
            # 1. 基础校验
            if not url or not date_str:
                continue
                
            # 2. 去重
            if url in seen_urls:
                continue
            
            # 3. 过期校验
            try:
                p_date = datetime.datetime.strptime(date_str, "%Y-%m-%d")
                if p_date < cutoff_date:
                    continue
            except ValueError:
                continue
                
            seen_urls.add(url)
            cleaned.append(p)
            
        return cleaned

    @staticmethod
    def merge_and_save_papers(topic, new_papers):
        """
        合并新旧论文并保存
        """
        # 1. 读取旧缓存
        old_data = PaperCacheManager.load_cached_papers(topic)
        existing_papers = old_data.get("papers", []) if old_data else []
        
        # 2. 合并列表 (简单的列表相加，后续 clean_cache 会去重)
        combined_papers = new_papers + existing_papers
        
        # 3. 清理与去重
        final_papers = PaperCacheManager.clean_cache(combined_papers)
        
        # 4. 保存
        PaperCacheManager.save_cached_papers(topic, final_papers)

    @staticmethod
    def save_cached_papers(topic, papers):
        cache_path = PaperCacheManager.get_cache_path(topic)
        data = {
            "updated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "papers": papers
        }
        try:
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            logger.info(f"已更新缓存: {topic}, 共 {len(papers)} 篇")
        except Exception as e:
            logger.error(f"写入缓存失败: {e}")

    @staticmethod
    def remove_papers(topic, paper_urls):
        """
        从缓存中移除指定的论文
        """
        if not paper_urls:
            return

        # 1. 读取
        data = PaperCacheManager.load_cached_papers(topic)
        if not data:
            return
        
        papers = data.get("papers", [])
        original_count = len(papers)
        
        # 2. 过滤
        target_urls = set(paper_urls)
        new_papers = [p for p in papers if p.get('url') not in target_urls]
        
        # 3. 保存 (如果有变化)
        if len(new_papers) < original_count:
            PaperCacheManager.save_cached_papers(topic, new_papers)
            logger.info(f"已从缓存中移除 {original_count - len(new_papers)} 篇文献 (无关或当日已发布)")

    @staticmethod
    def is_cache_expired(cache_data):
        if not cache_data:
            return True
        updated_at_str = cache_data.get("updated_at")
        if not updated_at_str:
            return True
        
        try:
            updated_at = datetime.datetime.strptime(updated_at_str, "%Y-%m-%d %H:%M:%S")
            # 超过配置的天数过期
            if (datetime.datetime.now() - updated_at).days >= Config.CACHE_EXPIRY_DAYS:
                return True
        except ValueError:
            return True
            
        return False

    @staticmethod
    def filter_papers_by_days(papers, days):
        """筛选指定天数内的论文"""
        cutoff_date = datetime.datetime.now() - datetime.timedelta(days=days)
        filtered = []
        for p in papers:
            p_date_str = p.get('date')
            if not p_date_str:
                continue
            try:
                # 尝试解析日期，支持 YYYY-MM-DD
                p_date = datetime.datetime.strptime(p_date_str, "%Y-%m-%d")
                if p_date >= cutoff_date:
                    filtered.append(p)
            except ValueError:
                continue
        return filtered
