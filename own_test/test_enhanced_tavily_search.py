#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试增强的Tavily搜索功能
包括URL验证和详细日志记录
"""

import asyncio
import logging
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.tools.tavily_search.tavily_search_results_with_images import TavilySearchWithImages

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('tavily_search_test.log', encoding='utf-8')
    ]
)

logger = logging.getLogger(__name__)

def test_sync_search():
    """
    测试同步搜索功能
    """
    logger.info("开始测试同步搜索功能")
    
    # 创建搜索工具实例
    search_tool = TavilySearchWithImages(
        max_results=5,
        validate_urls=True,
        log_detailed_results=True,
        min_score_threshold=0.1,
        max_page_results=3,
        max_image_results=2
    )
    
    # 执行搜索
    query = "Python机器学习最佳实践"
    logger.info(f"搜索查询: {query}")
    
    try:
        results, raw_results = search_tool._run(query)
        
        logger.info(f"搜索完成，返回 {len(results)} 个结果")
        
        # 分析结果
        page_results = [r for r in results if r.get('type') == 'page']
        image_results = [r for r in results if r.get('type') == 'image']
        
        logger.info(f"页面结果: {len(page_results)} 个")
        logger.info(f"图片结果: {len(image_results)} 个")
        
        # 统计URL可访问性
        accessible_count = sum(1 for r in results if r.get('is_accessible', False))
        total_count = len(results)
        accessibility_rate = (accessible_count / total_count * 100) if total_count > 0 else 0
        
        logger.info(f"URL可访问性统计: {accessible_count}/{total_count} ({accessibility_rate:.1f}%)")
        
        # 显示详细结果
        for i, result in enumerate(results, 1):
            logger.info(f"结果 {i}:")
            logger.info(f"  类型: {result.get('type', 'unknown')}")
            if result.get('type') == 'page':
                logger.info(f"  标题: {result.get('title', 'N/A')[:50]}...")
                logger.info(f"  URL: {result.get('url', 'N/A')}")
                logger.info(f"  评分: {result.get('score', 0):.4f}")
                logger.info(f"  可访问: {'✅' if result.get('is_accessible') else '❌'}")
                logger.info(f"  状态: {result.get('status_info', 'N/A')}")
                logger.info(f"  响应时间: {result.get('response_time', 0):.2f}s")
            elif result.get('type') == 'image':
                logger.info(f"  描述: {result.get('image_description', 'N/A')[:50]}...")
                logger.info(f"  图片URL: {result.get('image_url', 'N/A')}")
                logger.info(f"  可访问: {'✅' if result.get('is_accessible') else '❌'}")
        
        return True
        
    except Exception as e:
        logger.error(f"搜索失败: {e}")
        return False

async def test_async_search():
    """
    测试异步搜索功能
    """
    logger.info("开始测试异步搜索功能")
    
    # 创建搜索工具实例
    search_tool = TavilySearchWithImages(
        max_results=3,
        validate_urls=True,
        log_detailed_results=True,
        min_score_threshold=0.2,
        max_page_results=2,
        max_image_results=1
    )
    
    # 执行异步搜索
    query = "深度学习框架对比"
    logger.info(f"异步搜索查询: {query}")
    
    try:
        results, raw_results = await search_tool._arun(query)
        
        logger.info(f"异步搜索完成，返回 {len(results)} 个结果")
        
        # 简单统计
        accessible_count = sum(1 for r in results if r.get('is_accessible', False))
        logger.info(f"异步搜索URL可访问性: {accessible_count}/{len(results)}")
        
        return True
        
    except Exception as e:
        logger.error(f"异步搜索失败: {e}")
        return False

def test_different_configurations():
    """
    测试不同配置参数的效果
    """
    logger.info("测试不同配置参数")
    
    configurations = [
        {
            "name": "严格过滤",
            "config": {
                "min_score_threshold": 0.8,
                "max_page_results": 2,
                "validate_urls": True,
                "log_detailed_results": False
            }
        },
        {
            "name": "宽松过滤",
            "config": {
                "min_score_threshold": 0.1,
                "max_page_results": 5,
                "validate_urls": False,
                "log_detailed_results": True
            }
        }
    ]
    
    query = "人工智能发展趋势"
    
    for config_info in configurations:
        logger.info(f"\n测试配置: {config_info['name']}")
        
        search_tool = TavilySearchWithImages(
            max_results=3,
            **config_info['config']
        )
        
        try:
            results, _ = search_tool._run(query)
            logger.info(f"配置 '{config_info['name']}' 返回 {len(results)} 个结果")
            
        except Exception as e:
            logger.error(f"配置 '{config_info['name']}' 测试失败: {e}")

def main():
    """
    主测试函数
    """
    logger.info("=" * 80)
    logger.info("开始测试增强的Tavily搜索功能")
    logger.info("=" * 80)
    
    # 测试同步搜索
    logger.info("\n" + "=" * 40)
    logger.info("测试1: 同步搜索")
    logger.info("=" * 40)
    sync_success = test_sync_search()
    
    # 测试异步搜索
    logger.info("\n" + "=" * 40)
    logger.info("测试2: 异步搜索")
    logger.info("=" * 40)
    async_success = asyncio.run(test_async_search())
    
    # 测试不同配置
    logger.info("\n" + "=" * 40)
    logger.info("测试3: 不同配置参数")
    logger.info("=" * 40)
    test_different_configurations()
    
    # 总结
    logger.info("\n" + "=" * 80)
    logger.info("测试总结")
    logger.info("=" * 80)
    logger.info(f"同步搜索: {'✅ 成功' if sync_success else '❌ 失败'}")
    logger.info(f"异步搜索: {'✅ 成功' if async_success else '❌ 失败'}")
    logger.info("详细日志已保存到 tavily_search_test.log")
    logger.info("=" * 80)

if __name__ == "__main__":
    main()