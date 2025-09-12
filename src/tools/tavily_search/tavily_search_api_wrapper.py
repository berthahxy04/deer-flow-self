# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import json
import logging
import time
from typing import Dict, List, Optional, Tuple

import aiohttp
import requests
from langchain_tavily._utilities import TAVILY_API_URL
from langchain_tavily.tavily_search import (
    TavilySearchAPIWrapper as OriginalTavilySearchAPIWrapper,
)

logger = logging.getLogger(__name__)


def validate_url(url: str, timeout: int = 10, max_retries: int = 2) -> Tuple[bool, str, float]:
    """
    验证URL的可访问性
    
    Args:
        url: 要验证的URL
        timeout: 请求超时时间（秒）
        max_retries: 最大重试次数
    
    Returns:
        Tuple[bool, str, float]: (是否可访问, 状态信息, 响应时间)
    """
    if not url or not url.startswith(('http://', 'https://')):
        return False, "Invalid URL format", 0.0
    
    for attempt in range(max_retries + 1):
        try:
            start_time = time.time()
            response = requests.head(
                url, 
                timeout=timeout,
                allow_redirects=True,
                headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
            )
            response_time = time.time() - start_time
            
            if response.status_code < 400:
                return True, f"HTTP {response.status_code}", response_time
            else:
                return False, f"HTTP {response.status_code}", response_time
                
        except requests.exceptions.Timeout:
            if attempt < max_retries:
                time.sleep(1)  # 重试前等待1秒
                continue
            return False, "Timeout", timeout
        except requests.exceptions.ConnectionError:
            if attempt < max_retries:
                time.sleep(1)
                continue
            return False, "Connection Error", 0.0
        except Exception as e:
            if attempt < max_retries:
                time.sleep(1)
                continue
            return False, f"Error: {str(e)[:50]}", 0.0
    
    return False, "Max retries exceeded", 0.0


class EnhancedTavilySearchAPIWrapper(OriginalTavilySearchAPIWrapper):
    def raw_results(
        self,
        query: str,
        max_results: Optional[int] = 10,
        search_depth: Optional[str] = "advanced",
        include_domains: Optional[List[str]] = [],
        exclude_domains: Optional[List[str]] = [],
        include_answer: Optional[bool] = False,
        include_raw_content: Optional[bool] = False,
        include_images: Optional[bool] = False,
        include_image_descriptions: Optional[bool] = False,
    ) -> Dict:
        params = {
            "api_key": self.tavily_api_key.get_secret_value(),
            "query": query,
            "max_results": max_results,
            "search_depth": search_depth,
            "include_domains": include_domains,
            "exclude_domains": exclude_domains,
            "include_answer": include_answer,
            "include_raw_content": include_raw_content,
            "include_images": include_images,
            "include_image_descriptions": include_image_descriptions,
        }
        response = requests.post(
            # type: ignore
            f"{TAVILY_API_URL}/search",
            json=params,
        )
        response.raise_for_status()
        return response.json()

    async def raw_results_async(
        self,
        query: str,
        max_results: Optional[int] = 10,
        search_depth: Optional[str] = "advanced",
        include_domains: Optional[List[str]] = [],
        exclude_domains: Optional[List[str]] = [],
        include_answer: Optional[bool] = False,
        include_raw_content: Optional[bool] = False,
        include_images: Optional[bool] = False,
        include_image_descriptions: Optional[bool] = False,
    ) -> Dict:
        """Get results from the Tavily Search API asynchronously."""

        # Function to perform the API call
        async def fetch() -> str:
            params = {
                "api_key": self.tavily_api_key.get_secret_value(),
                "query": query,
                "max_results": max_results,
                "search_depth": search_depth,
                "include_domains": include_domains,
                "exclude_domains": exclude_domains,
                "include_answer": include_answer,
                "include_raw_content": include_raw_content,
                "include_images": include_images,
                "include_image_descriptions": include_image_descriptions,
            }
            async with aiohttp.ClientSession(trust_env=True) as session:
                async with session.post(f"{TAVILY_API_URL}/search", json=params) as res:
                    if res.status == 200:
                        data = await res.text()
                        return data
                    else:
                        raise Exception(f"Error {res.status}: {res.reason}")

        results_json_str = await fetch()
        return json.loads(results_json_str)

    def clean_results_with_images(
            self, 
            raw_results: Dict[str, List[Dict]], 
            min_score_threshold: float = 0.1,  # 最低评分阈值
            max_page_results: Optional[int] = None,  # 最大页面结果数（None表示不限制）
            max_image_results: Optional[int] = None,     # 最大图片结果数（None表示不限制）
            validate_urls: bool = True,        # 是否验证URL可访问性
            log_detailed_results: bool = True, # 是否记录详细的搜索结果日志
            enable_smart_filtering: bool = True, # 是否启用智能筛选（从更多结果中选择最相关的）
            filter_inaccessible: bool = True,  # 是否过滤不可访问的URL
            content_max_length: int = 500      # 内容最大长度限制
        ) -> List[Dict]:
            """
            清理搜索结果并添加智能筛选、相关性过滤、URL验证和详细日志记录
        
            Args:
                raw_results: 原始搜索结果
                min_score_threshold: 最低评分阈值，低于此值的结果将被过滤
                max_page_results: 最大页面结果数量，默认5个最相关的
                max_image_results: 最大图片结果数量，None表示不限制
                validate_urls: 是否验证URL可访问性
                log_detailed_results: 是否记录详细的搜索结果日志
                enable_smart_filtering: 是否启用智能筛选（从更多结果中选择最相关的）
            
            Returns:
                清理并过滤后的搜索结果列表
            """
            results = raw_results.get("results", [])
            clean_results = []
            
            # 统计信息
            total_urls = len(results)
            accessible_urls = 0
            filtered_by_score = 0
            validation_times = []
            
            if log_detailed_results:
                logger.info(f"开始处理搜索结果: 总共 {total_urls} 个URL")
                logger.info(f"配置参数: 最低评分阈值={min_score_threshold}, 最大页面结果={max_page_results}, URL验证={validate_urls}, 智能筛选={enable_smart_filtering}")
            
            # 智能筛选：如果启用智能筛选且设置了页面结果限制，先进行预处理和排序
            if enable_smart_filtering and max_page_results is not None and len(results) > max_page_results:
                if log_detailed_results:
                    logger.info(f"🧠 启用智能筛选: 从 {len(results)} 个结果中选择最相关的 {max_page_results} 个")
                
                # 计算综合相关性评分
                scored_results = []
                for result in results:
                    score = result.get("score", 0)
                    title = result.get("title", "")
                    content = result.get("content", "")
                    
                    # 跳过评分过低的结果
                    if score < min_score_threshold:
                        continue
                    
                    # 计算综合评分（基于原始评分、标题长度、内容长度等因素）
                    title_quality = min(len(title) / 100, 1.0)  # 标题质量（长度适中更好）
                    content_quality = min(len(content) / 500, 1.0)  # 内容质量
                    
                    # 综合评分：原始评分占70%，标题质量占15%，内容质量占15%
                    comprehensive_score = score * 0.7 + title_quality * 0.15 + content_quality * 0.15
                    
                    scored_results.append({
                        'result': result,
                        'original_score': score,
                        'comprehensive_score': comprehensive_score,
                        'title_quality': title_quality,
                        'content_quality': content_quality
                    })
                
                # 按综合评分排序，选择最相关的结果
                scored_results.sort(key=lambda x: x['comprehensive_score'], reverse=True)
                results = [item['result'] for item in scored_results[:max_page_results * 2]]  # 取2倍数量用于后续URL验证
                
                if log_detailed_results:
                    logger.info(f"📊 智能筛选完成: 预选了 {len(results)} 个高质量结果进行URL验证")
                    for i, item in enumerate(scored_results[:5], 1):  # 显示前5个的评分详情
                        logger.info(f"  排名{i}: 原始评分={item['original_score']:.3f}, 综合评分={item['comprehensive_score']:.3f}, 标题质量={item['title_quality']:.3f}, 内容质量={item['content_quality']:.3f}")
        
            # 处理页面结果 - 添加评分过滤、URL验证和详细日志
            page_count = 0
            for i, result in enumerate(results, 1):
                url = result.get("url", "")
                title = result.get("title", "未知标题")
                score = result.get("score", 0)
                
                if log_detailed_results:
                    logger.info(f"处理URL {i}/{total_urls}: {title[:50]}...")
                    logger.info(f"  URL: {url}")
                    logger.info(f"  评分: {score:.4f}")
                
                # 检查评分阈值
                if score < min_score_threshold:
                    filtered_by_score += 1
                    if log_detailed_results:
                        logger.info(f"  ❌ 评分过低，已过滤 (阈值: {min_score_threshold})")
                    continue
                
                # 检查数量限制
                if max_page_results is not None and page_count >= max_page_results:
                    if log_detailed_results:
                        logger.info(f"  ⏹️ 已达到最大页面结果数限制: {max_page_results}")
                    break
                
                # URL验证
                is_accessible = True
                status_info = "未验证"
                response_time = 0.0
                
                if validate_urls:
                    if log_detailed_results:
                        logger.info(f"  🔍 验证URL可访问性...")
                    
                    is_accessible, status_info, response_time = validate_url(url)
                    validation_times.append(response_time)
                    
                    if log_detailed_results:
                        status_emoji = "✅" if is_accessible else "❌"
                        logger.info(f"  {status_emoji} 验证结果: {status_info} (响应时间: {response_time:.2f}s)")
                    
                    if is_accessible:
                        accessible_urls += 1
                
                # 过滤低分不可访问的数据
                if filter_inaccessible and validate_urls and not is_accessible:
                    if log_detailed_results:
                        logger.info(f"  🚫 过滤不可访问URL: {url}")
                    continue
                
                # 保留完整内容，不进行长度限制
                content = result.get("content", "")
                # 移除内容长度限制，保持原始完整内容
                if log_detailed_results and len(content) > content_max_length:
                    logger.info(f"  📝 内容长度: {len(content)} 字符 (保留完整内容)")
                
                clean_result = {
                    "type": "page",
                    "title": title,
                    "url": url,
                    "content": content,
                    "score": score,
                    "is_accessible": is_accessible,
                    "status_info": status_info,
                    "response_time": response_time
                }
                
                if raw_content := result.get("raw_content"):
                    # 保留完整的raw_content，不进行长度限制
                    clean_result["raw_content"] = raw_content
                    if log_detailed_results and len(raw_content) > content_max_length:
                        logger.info(f"  📝 原始内容长度: {len(raw_content)} 字符 (保留完整内容)")
                    
                clean_results.append(clean_result)
                page_count += 1
                
                if log_detailed_results:
                    logger.info(f"  ✅ 已添加到结果列表")
        
            # 处理图片结果
            images = raw_results.get("images", [])
            image_count = 0
            
            if images and log_detailed_results:
                logger.info(f"处理图片结果: 总共 {len(images)} 个图片")
            
            for i, image in enumerate(images, 1):
                # 检查数量限制
                if max_image_results is not None and image_count >= max_image_results:
                    if log_detailed_results:
                        logger.info(f"已达到最大图片结果数限制: {max_image_results}")
                    break
                
                image_url = image.get("url", "")
                description = image.get("description", "无描述") or "无描述"
                
                if log_detailed_results:
                    logger.info(f"处理图片 {i}/{len(images)}: {description[:30]}...")
                    logger.info(f"  图片URL: {image_url}")
                
                # 图片URL验证（可选）
                is_accessible = True
                status_info = "未验证"
                response_time = 0.0
                
                if validate_urls and image_url:
                    is_accessible, status_info, response_time = validate_url(image_url)
                    if log_detailed_results:
                        status_emoji = "✅" if is_accessible else "❌"
                        logger.info(f"  {status_emoji} 图片验证: {status_info}")
                
                clean_result = {
                    "type": "image",
                    "image_url": image_url,
                    "image_description": description,
                    "is_accessible": is_accessible,
                    "status_info": status_info,
                    "response_time": response_time
                }
                clean_results.append(clean_result)
                image_count += 1
            
            # 记录汇总统计信息
            if log_detailed_results:
                logger.info("=" * 60)
                logger.info("搜索结果处理完成 - 汇总统计:")
                logger.info(f"  📊 总URL数量: {total_urls}")
                logger.info(f"  ✅ 可访问URL: {accessible_urls}")
                logger.info(f"  ❌ 不可访问URL: {total_urls - accessible_urls}")
                logger.info(f"  🔽 评分过滤: {filtered_by_score}")
                logger.info(f"  📄 最终页面结果: {page_count}")
                logger.info(f"  🖼️ 最终图片结果: {image_count}")
                
                if validate_urls and validation_times:
                    avg_response_time = sum(validation_times) / len(validation_times)
                    accessibility_rate = (accessible_urls / total_urls * 100) if total_urls > 0 else 0
                    logger.info(f"  ⏱️ 平均响应时间: {avg_response_time:.2f}s")
                    logger.info(f"  📈 URL可访问率: {accessibility_rate:.1f}%")
                
                logger.info("=" * 60)
            
            return clean_results