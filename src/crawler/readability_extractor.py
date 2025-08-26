# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

from readabilipy import simple_json_from_html_string

from .article import Article


class ReadabilityExtractor:
    def extract_article(self, html: str) -> Article:
        """从HTML字符串中提取文章内容
        
        Args:
            html: HTML字符串内容
            
        Returns:
            Article: 提取的文章对象
            
        Raises:
            ValueError: 当HTML内容为空或无效时
        """
        if not html or html.strip() == "":
            raise ValueError("HTML content is empty or None")
            
        try:
            article = simple_json_from_html_string(html, use_readability=True)
            if not article:
                raise ValueError("Failed to extract article from HTML")
                
            return Article(
                title=article.get("title"),
                html_content=article.get("content"),
            )
        except Exception as e:
            raise ValueError(f"Error extracting article: {str(e)}") from e
