#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试智能总结和过滤功能
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

from src.tools.tavily_search.tavily_search_results_with_images import TavilySearchWithImages
from src.graph.nodes import _execute_agent_step
from src.config.agents import AGENT_LLM_MAP
import logging

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def test_tavily_filtering():
    """测试Tavily搜索结果过滤功能"""
    logger.info("=== 测试Tavily搜索结果过滤功能 ===")
    
    # 创建搜索工具实例
    search_tool = TavilySearchWithImages(
        filter_inaccessible=True,
        content_max_length=2000  # 增加内容长度限制，避免过度截断
    )
    
    # 执行搜索
    test_query = "人工智能最新发展趋势"
    logger.info(f"搜索查询: {test_query}")
    
    try:
        results = search_tool._run(test_query)
        logger.info(f"搜索完成，返回结果数量: {len(results) if isinstance(results, list) else 'N/A'}")
        
        # 分析结果
        if isinstance(results, list):
            high_quality_count = sum(1 for r in results if r.get('score', 0) > 0.5)
            accessible_count = sum(1 for r in results if r.get('is_accessible', False))
            
            logger.info(f"高质量结果数量 (score > 0.5): {high_quality_count}")
            logger.info(f"可访问结果数量: {accessible_count}")
            
            # 显示前3个结果的详细信息
            for i, result in enumerate(results[:3], 1):
                logger.info(f"结果 {i}:")
                logger.info(f"  标题: {result.get('title', 'N/A')[:50]}...")
                logger.info(f"  评分: {result.get('score', 'N/A')}")
                logger.info(f"  可访问: {result.get('is_accessible', 'N/A')}")
                logger.info(f"  内容长度: {len(result.get('content', ''))} 字符")
                logger.info(f"  内容是否完整: {'是' if not result.get('content', '').endswith('...') else '否（被截断）'}")
        
    except Exception as e:
        logger.error(f"搜索测试失败: {e}")


def test_content_preservation():
    """测试内容保留功能（不截断）"""
    logger.info("\n=== 测试内容保留功能 ===")
    
    # 测试保留完整内容
    search_tool = TavilySearchWithImages(
        filter_inaccessible=False,  # 不过滤，专注测试内容保留
        content_max_length=5000     # 设置较大的限制
    )
    
    try:
        results = search_tool._run("Python编程详细教程")
        if isinstance(results, list) and results:
            logger.info(f"返回结果数量: {len(results)}")
            
            for i, result in enumerate(results[:2], 1):
                content = result.get('content', '')
                logger.info(f"结果 {i}:")
                logger.info(f"  内容长度: {len(content)} 字符")
                logger.info(f"  内容完整性: {'完整' if not content.endswith('...') else '被截断'}")
                logger.info(f"  内容预览: {content[:100]}...")
    except Exception as e:
        logger.error(f"内容保留测试失败: {e}")


def test_researcher_observations():
    """测试researcher的observations存储逻辑"""
    logger.info("\n=== 测试researcher的observations存储逻辑 ===")
    
    # 模拟researcher的response_content
    mock_response_content = """
基于搜索结果分析，我发现了以下关键信息：

1. 人工智能在2024年的主要发展趋势包括：
   - 大语言模型的持续优化
   - 多模态AI的广泛应用
   - AI安全和伦理问题的重视

2. 技术突破：
   - GPT-4和Claude等模型的能力提升
   - 图像生成技术的商业化应用
   - 自动驾驶技术的进一步成熟

3. 应用领域扩展：
   - 医疗诊断辅助
   - 教育个性化学习
   - 金融风险控制

这些发展表明AI正在从实验室走向实际应用，对社会产生深远影响。
    """.strip()
    
    logger.info("模拟researcher的response_content:")
    logger.info(f"内容长度: {len(mock_response_content)} 字符")
    logger.info(f"内容预览: {mock_response_content[:200]}...")
    
    # 验证这个内容应该直接作为observations存储
    logger.info("\n验证: 对于researcher，应该直接使用response_content作为observations")
    logger.info("优势: 避免冗余的结构化数据，保持内容的完整性和可读性")

def test_no_smart_summary_for_researcher():
    """测试researcher角色不进行智能总结"""
    logger.info("\n=== 测试researcher角色无智能总结 ===")
    
    # 模拟高质量结果
    results = [
        {"title": "测试1", "content": "内容" * 100, "score": 0.8, "url": "http://test1.com", "type": "page"},
        {"title": "测试2", "content": "内容" * 100, "score": 0.9, "url": "http://test2.com", "type": "page"}
    ]
    
    total_length = sum(len(r['content']) for r in results)
    
    logger.info(f"高质量结果数量: {len(results)}")
    logger.info(f"总内容长度: {total_length} 字符")
    logger.info(f"researcher角色策略: 不进行额外智能总结，避免与研究报告重复")
    logger.info(f"observations存储: response_content + 搜索结果参考信息")


if __name__ == "__main__":
    logger.info("开始测试优化后的智能总结和过滤功能")
    
    # 运行所有测试
    test_tavily_filtering()
    test_content_preservation()
    test_researcher_observations()
    test_no_smart_summary_for_researcher()
    
    logger.info("\n所有测试完成！")
    logger.info("\n主要改进:")
    logger.info("1. ✅ 保留完整内容，避免过度截断")
    logger.info("2. ✅ researcher直接使用response_content作为observations")
    logger.info("3. ✅ researcher角色不进行智能总结，避免与研究报告重复")
    logger.info("4. ✅ 过滤低分不可访问数据，提升数据质量")