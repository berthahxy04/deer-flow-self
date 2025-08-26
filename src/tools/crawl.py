# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import logging
from typing import Annotated

from langchain_core.tools import tool

from src.crawler import Crawler

from .decorators import log_io

logger = logging.getLogger(__name__)


@tool
@log_io
def crawl_tool(
    url: Annotated[str, "The url to crawl."],
) -> str:
    """使用此工具爬取URL并获取Markdown格式的可读内容
    
    Args:
        url: 要爬取的URL地址
        
    Returns:
        str: 包含URL和爬取内容的字典，或错误信息
    """
    try:
        crawler = Crawler()
        article = crawler.crawl(url)
        return {"url": url, "crawled_content": article.to_markdown()[:1000]}
    except ValueError as e:
        # 处理HTML内容为空或提取失败的情况
        error_msg = f"Failed to extract content from {url}. The webpage may be empty, protected, or contain invalid content. Error: {str(e)}"
        logger.warning(error_msg)
        return error_msg
    except Exception as e:
        # 处理其他异常（网络错误、解析错误等）
        error_msg = f"Failed to crawl {url}. Error: {repr(e)}"
        logger.error(error_msg)
        return error_msg
