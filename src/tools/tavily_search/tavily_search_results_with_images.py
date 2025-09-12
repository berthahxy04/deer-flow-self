# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import json
import logging
from typing import Dict, List, Optional, Tuple, Union

from langchain.callbacks.manager import (
    AsyncCallbackManagerForToolRun,
    CallbackManagerForToolRun,
)
from langchain_tavily.tavily_search import TavilySearch
from pydantic import Field

from src.tools.tavily_search.tavily_search_api_wrapper import (
    EnhancedTavilySearchAPIWrapper,
)

logger = logging.getLogger(__name__)


class TavilySearchWithImages(TavilySearch):  # type: ignore[override, override]
    """Tool that queries the Tavily Search API and gets back json.

    Setup:
        Install ``langchain-openai`` and ``tavily-python``, and set environment variable ``TAVILY_API_KEY``.

        .. code-block:: bash

            pip install -U langchain-community tavily-python
            export TAVILY_API_KEY="your-api-key"

    Instantiate:

        .. code-block:: python

            from langchain_tavily.tavily_search import TavilySearch

            tool = TavilySearch(
                max_results=10,
                include_answer=True,
                include_raw_content=False,
                include_images=True,
                include_image_descriptions=True,
                # search_depth="advanced",
                # include_domains = []
                # exclude_domains = []
            )

    Invoke directly with args:

        .. code-block:: python

            tool.invoke({'query': 'who won the last french open'})

        .. code-block:: json

            {
                "url": "https://www.nytimes.com...",
                "content": "Novak Djokovic won the last French Open by beating Casper Ruud ..."
            }

    Invoke with tool call:

        .. code-block:: python

            tool.invoke({"args": {'query': 'who won the last french open'}, "type": "tool_call", "id": "foo", "name": "tavily"})

        .. code-block:: python

            ToolMessage(
                content='{ "url": "https://www.nytimes.com...", "content": "Novak Djokovic won the last French Open by beating Casper Ruud ..." }',
                artifact={
                    'query': 'who won the last french open',
                    'follow_up_questions': None,
                    'answer': 'Novak ...',
                    'images': [
                        'https://www.amny.com/wp-content/uploads/2023/06/AP23162622181176-1200x800.jpg',
                        ...
                        ],
                    'results': [
                        {
                            'title': 'Djokovic ...',
                            'url': 'https://www.nytimes.com...',
                            'content': "Novak...",
                            'score': 0.99505633,
                            'raw_content': 'Tennis\nNovak ...'
                        },
                        ...
                    ],
                    'response_time': 2.92
                },
                tool_call_id='1',
                name='tavily_search_results_json',
            )

    """  # noqa: E501

    include_image_descriptions: bool = False
    """Include a image descriptions in the response.

    Default is False.
    """
    
    validate_urls: bool = True
    """是否验证URL可访问性。
    
    Default is True.
    """
    
    log_detailed_results: bool = True
    """是否记录详细的搜索结果日志。
    
    Default is True.
    """
    
    min_score_threshold: float = 0.1
    """最低评分阈值，低于此值的结果将被过滤。
    
    Default is 0.1.
    """
    
    max_page_results: Optional[int] = None
    """最大页面结果数量，None表示不限制。
    
    Default is None.
    """
    
    max_image_results: Optional[int] = None
    """最大图片结果数量，None表示不限制。
    
    Default is None.
    """
    
    enable_smart_filtering: bool = True
    """是否启用智能筛选，从更多结果中选择最相关的。
    
    Default is True.
    """
    
    filter_inaccessible: bool = True
    """是否过滤不可访问的URL。
    
    Default is True.
    """
    
    content_max_length: int = 500
    """内容最大长度限制。
    
    Default is 500.
    """

    api_wrapper: EnhancedTavilySearchAPIWrapper = Field(
        default_factory=EnhancedTavilySearchAPIWrapper
    )  # type: ignore[arg-type]
    
    def __init__(self, **kwargs):
        """初始化TavilySearchWithImages。
        
        确保max_results和include_raw_content参数被正确设置。
        """
        # 如果没有设置max_results，使用默认值10
        if 'max_results' not in kwargs or kwargs['max_results'] is None:
            kwargs['max_results'] = 10
        
        # 如果没有设置include_raw_content，使用默认值False
        if 'include_raw_content' not in kwargs or kwargs['include_raw_content'] is None:
            kwargs['include_raw_content'] = False
        
        super().__init__(**kwargs)

    def _run(
        self,
        query: str,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        search_depth: Optional[str] = None,
        include_images: Optional[bool] = None,
        time_range: Optional[str] = None,
        topic: Optional[str] = None,
        include_favicon: Optional[bool] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        run_manager: Optional[CallbackManagerForToolRun] = None,
    ) -> Union[List[Dict[str, str]], str]:
        """Use the tool."""
        # 使用传入的参数，如果为None则使用实例属性
        actual_include_domains = include_domains if include_domains is not None else self.include_domains
        actual_exclude_domains = exclude_domains if exclude_domains is not None else self.exclude_domains
        actual_search_depth = search_depth if search_depth is not None else self.search_depth
        actual_include_images = include_images if include_images is not None else self.include_images
        
        # TODO: remove try/except, should be handled by BaseTool
        try:
            raw_results = self.api_wrapper.raw_results(
                query,
                self.max_results,
                actual_search_depth,
                actual_include_domains,
                actual_exclude_domains,
                self.include_answer,
                self.include_raw_content,
                actual_include_images,
                self.include_image_descriptions,
            )
        except Exception as e:
            return repr(e), {}
        cleaned_results = self.api_wrapper.clean_results_with_images(
            raw_results,
            min_score_threshold=self.min_score_threshold,
            max_page_results=self.max_page_results,
            max_image_results=self.max_image_results,
            validate_urls=self.validate_urls,
            log_detailed_results=self.log_detailed_results,
            enable_smart_filtering=self.enable_smart_filtering,
            filter_inaccessible=self.filter_inaccessible,
            content_max_length=self.content_max_length
        )
        logger.debug(
            "sync: %s", json.dumps(cleaned_results, indent=2, ensure_ascii=False)
        )
        # 只返回cleaned_results，避免元组导致的JSON序列化问题
        # raw_results可以通过日志查看，前端主要需要cleaned_results
        return cleaned_results

    async def _arun(
        self,
        query: str,
        include_domains: Optional[List[str]] = None,
        exclude_domains: Optional[List[str]] = None,
        search_depth: Optional[str] = None,
        include_images: Optional[bool] = None,
        time_range: Optional[str] = None,
        topic: Optional[str] = None,
        include_favicon: Optional[bool] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        run_manager: Optional[AsyncCallbackManagerForToolRun] = None,
    ) -> Union[List[Dict[str, str]], str]:
        """Use the tool asynchronously."""
        # 使用传入的参数，如果为None则使用实例属性
        actual_include_domains = include_domains if include_domains is not None else self.include_domains
        actual_exclude_domains = exclude_domains if exclude_domains is not None else self.exclude_domains
        actual_search_depth = search_depth if search_depth is not None else self.search_depth
        actual_include_images = include_images if include_images is not None else self.include_images
        
        try:
            raw_results = await self.api_wrapper.raw_results_async(
                query,
                self.max_results,
                actual_search_depth,
                actual_include_domains,
                actual_exclude_domains,
                self.include_answer,
                self.include_raw_content,
                actual_include_images,
                self.include_image_descriptions,
            )
        except Exception as e:
            return repr(e), {}
        cleaned_results = self.api_wrapper.clean_results_with_images(
            raw_results,
            min_score_threshold=self.min_score_threshold,
            max_page_results=self.max_page_results,
            max_image_results=self.max_image_results,
            validate_urls=self.validate_urls,
            log_detailed_results=self.log_detailed_results,
            enable_smart_filtering=self.enable_smart_filtering,
            filter_inaccessible=self.filter_inaccessible,
            content_max_length=self.content_max_length
        )
        logger.debug(
            "async: %s", json.dumps(cleaned_results, indent=2, ensure_ascii=False)
        )
        # 只返回cleaned_results，避免元组导致的JSON序列化问题
        # raw_results可以通过日志查看，前端主要需要cleaned_results
        return cleaned_results
