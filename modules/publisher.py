import os
import datetime
import git
from config.settings import Config
from utils.logger import logger

class BlogPublisher:
    def __init__(self):
        if not Config.REPO_PATH:
            raise ValueError("需要在 .env 中配置 BLOG_REPO_PATH")
        self.repo = git.Repo(Config.REPO_PATH)
        self.posts_dir = os.path.join(Config.REPO_PATH, Config.POSTS_DIR)

    def git_pull(self):
        """执行 Git Pull"""
        logger.info(f"正在切换到分支 {Config.GIT_BRANCH} 并拉取最新代码...")
        self.repo.git.checkout(Config.GIT_BRANCH)
        self.repo.remotes.origin.pull()
        logger.info("Git Pull 完成。")

    def save_post(self, content, topic="生态水文"):
        """保存文章到本地文件，不执行 Git 操作"""
        today_str = datetime.datetime.now().strftime("%Y-%m-%d")
        # 处理 topic 中的空格，转为下划线，方便做文件名
        safe_topic = topic.replace(" ", "_")
        file_name = f"daily-paper-{safe_topic}-{today_str}.md"
        file_path = os.path.join(self.posts_dir, file_name)

        # 添加 Front Matter (适用于 Hugo/Hexo/Jekyll)
        final_content = f"""---
title: "{topic}前沿日报 - {today_str}"
published: {today_str}
description: “{topic}领域最新论文综述-{today_str}”
date: {today_str}
tags:
  - {topic}
category: 文献帖
series: {topic}日报
draft: false
author: 🐟
---

{content}

---

*本文由自动化脚本生成，内容基于最新的{topic}领域论文。如有任何建议，欢迎提出！*
"""
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(final_content)
        
        logger.info(f"文件已生成: {file_name}")
        return file_path

    def git_push(self, file_paths):
        """执行 Git Add, Commit, Push"""
        if not file_paths:
            logger.warning("没有文件需要提交。")
            return

        try:
            logger.info(f"正在提交 {len(file_paths)} 个文件...")
            self.repo.index.add(file_paths)
            
            today_str = datetime.datetime.now().strftime("%Y-%m-%d")
            commit_msg = f"Auto-update: Daily papers for multiple topics {today_str}"
            
            self.repo.index.commit(commit_msg)
            self.repo.remotes.origin.push()
            logger.info("🎉 成功 Push 所有更改到 GitHub！")
        except Exception as e:
            logger.error(f"Git Push 操作失败: {e}")

    def publish(self, content, topic="生态水文"):
        """(旧接口兼容) 单个发布流程"""
        self.git_pull()
        file_path = self.save_post(content, topic)
        self.git_push([file_path])