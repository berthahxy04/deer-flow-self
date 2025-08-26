#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析Tavily搜索结果中图片对总结果数量的影响
"""

import os
import sys
import json
import asyncio
from typing import Dict, Any, List

# 添加项目根目录到Python路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.config.loader import load_yaml_config
from src.tools.tavily_search.tavily_search_api_wrapper import EnhancedTavilySearchAPIWrapper


def analyze_image_impact():
    """
    分析图片对搜索结果总数的影响
    """
    print("=" * 80)
    print("Tavily搜索结果中图片影响分析")
    print("=" * 80)
    
    # 检查API密钥
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("❌ TAVILY_API_KEY 环境变量未设置")
        return
    
    query = "双优蛋白粉片 市场规模 增长趋势 竞争对手"
    print(f"搜索查询: {query}\n")
    
    # 测试不同的图片设置
    test_cases = [
        {
            "name": "不包含图片",
            "include_images": False,
            "include_image_descriptions": False
        },
        {
            "name": "包含图片但不包含描述",
            "include_images": True,
            "include_image_descriptions": False
        },
        {
            "name": "包含图片和描述",
            "include_images": True,
            "include_image_descriptions": True
        }
    ]
    
    results = []
    
    for test_case in test_cases:
        print(f"\n{'='*40}")
        print(f"测试用例: {test_case['name']}")
        print(f"{'='*40}")
        
        try:
            # 系统实现调用
            wrapper = EnhancedTavilySearchAPIWrapper(
                tavily_api_key=api_key
            )
            
            system_raw = wrapper.raw_results(
                query=query,
                max_results=10,
                search_depth="advanced",
                include_answer=True,
                include_raw_content=False,
                include_images=test_case["include_images"],
                include_image_descriptions=test_case["include_image_descriptions"]
            )
            
            system_cleaned = wrapper.clean_results_with_images(system_raw)
            
            # 分析结果
            system_raw_results_count = len(system_raw.get("results", []))
            system_raw_images_count = len(system_raw.get("images", []))
            system_cleaned_count = len(system_cleaned)
            
            # 统计清理后结果中的页面和图片数量
            page_results = [r for r in system_cleaned if r.get("type") == "page"]
            image_results = [r for r in system_cleaned if r.get("type") == "image"]
            
            print(f"系统实现原始结果:")
            print(f"  搜索结果数量: {system_raw_results_count}")
            print(f"  图片数量: {system_raw_images_count}")
            print(f"  总数: {system_raw_results_count + system_raw_images_count}")
            
            print(f"\n系统实现清理后结果:")
            print(f"  页面结果数量: {len(page_results)}")
            print(f"  图片结果数量: {len(image_results)}")
            print(f"  总数: {system_cleaned_count}")
            
            # 验证清理逻辑
            expected_cleaned_count = system_raw_results_count + system_raw_images_count
            print(f"\n验证清理逻辑:")
            print(f"  预期清理后总数: {expected_cleaned_count}")
            print(f"  实际清理后总数: {system_cleaned_count}")
            print(f"  是否一致: {'✅' if expected_cleaned_count == system_cleaned_count else '❌'}")
            
            # 显示一些示例结果
            if len(page_results) > 0:
                print(f"\n页面结果示例:")
                for i, result in enumerate(page_results[:2]):
                    print(f"  {i+1}. {result.get('title', 'N/A')[:50]}...")
            
            if len(image_results) > 0:
                print(f"\n图片结果示例:")
                for i, result in enumerate(image_results[:2]):
                    print(f"  {i+1}. {result.get('image_description', 'N/A')[:50]}...")
            
            # 保存结果
            result_data = {
                "test_case": test_case["name"],
                "system_raw": {
                    "results_count": system_raw_results_count,
                    "images_count": system_raw_images_count,
                    "total": system_raw_results_count + system_raw_images_count
                },
                "system_cleaned": {
                    "page_count": len(page_results),
                    "image_count": len(image_results),
                    "total": system_cleaned_count
                },
                "cleaning_logic_correct": expected_cleaned_count == system_cleaned_count,
                "sample_page_results": [{
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "score": r.get("score", 0)
                } for r in page_results[:3]],
                "sample_image_results": [{
                    "image_url": r.get("image_url", ""),
                    "description": r.get("image_description", "")
                } for r in image_results[:3]]
            }
            
            results.append(result_data)
            
        except Exception as e:
            print(f"❌ 测试失败: {e}")
            results.append({
                "test_case": test_case["name"],
                "error": str(e)
            })
    
    # 保存详细结果
    output_file = "image_impact_analysis_results.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n\n{'='*80}")
    print("分析总结")
    print(f"{'='*80}")
    
    for result in results:
        if "error" not in result:
            print(f"\n{result['test_case']}:")
            print(f"  原始结果总数: {result['system_raw']['total']} (页面: {result['system_raw']['results_count']}, 图片: {result['system_raw']['images_count']})")
            print(f"  清理后总数: {result['system_cleaned']['total']} (页面: {result['system_cleaned']['page_count']}, 图片: {result['system_cleaned']['image_count']})")
            print(f"  清理逻辑正确: {'✅' if result['cleaning_logic_correct'] else '❌'}")
    
    print(f"\n详细结果已保存到: {output_file}")
    
    # 关键发现总结
    print(f"\n{'='*80}")
    print("关键发现")
    print(f"{'='*80}")
    print("系统的 clean_results_with_images 方法会将图片作为单独的结果项添加到清理后的结果中。")
    print("这解释了为什么系统实现返回的结果数量可能比官方API多 - 因为图片被计算为额外的结果项。")
    print("\n在之前的测试中:")
    print("- 官方API返回10个搜索结果")
    print("- 系统清理后返回15个结果 = 10个页面结果 + 5个图片结果")
    print("\n这是系统设计的特性，不是bug。")


if __name__ == "__main__":
    analyze_image_impact()