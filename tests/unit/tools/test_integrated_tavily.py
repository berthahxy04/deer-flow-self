#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tavily搜索引擎综合测试脚本

功能：
1. 测试搜索结果质量（相关性过滤、评分分布）
2. 验证搜索结果URL的真实性和可访问性
3. 对比不同过滤阈值的效果
4. 生成详细的测试报告
"""

import json
import os
import sys
import requests
from urllib.parse import urlparse
from typing import Dict, List, Any
from datetime import datetime

# 添加项目根目录到Python路径
sys.path.append('/home/admin1/work/deer-flow')

from src.tools.tavily_search.tavily_search_api_wrapper import EnhancedTavilySearchAPIWrapper
from src.config import SELECTED_SEARCH_ENGINE, SearchEngine
from src.tools.search import get_web_search_tool


def validate_url(url: str) -> Dict[str, Any]:
    """
    验证URL的有效性和可访问性
    
    Args:
        url: 要验证的URL
        
    Returns:
        包含验证结果的字典
    """
    result = {
        'url': url,
        'valid': False,
        'status_code': None,
        'error': None,
        'accessible': False
    }
    
    try:
        # 检查URL格式
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            result['error'] = 'Invalid URL format'
            return result
            
        result['valid'] = True
        
        # 尝试访问URL（减少超时时间）
        response = requests.head(url, timeout=5, allow_redirects=True)
        result['status_code'] = response.status_code
        result['accessible'] = response.status_code < 400
        
    except requests.exceptions.RequestException as e:
        result['error'] = str(e)
    except Exception as e:
        result['error'] = f'Unexpected error: {str(e)}'
        
    return result


def test_search_quality_and_urls(query: str, wrapper: EnhancedTavilySearchAPIWrapper) -> Dict[str, Any]:
    """
    测试单个查询的搜索质量和URL有效性
    
    Args:
        query: 搜索查询
        wrapper: Tavily搜索包装器
        
    Returns:
        测试结果字典
    """
    print(f"\n{'='*80}")
    print(f"测试查询: {query}")
    print(f"{'='*80}")
    
    test_result = {
        'query': query,
        'timestamp': datetime.now().isoformat(),
        'raw_results_count': 0,
        'filtered_results': [],
        'url_validation': [],
        'quality_metrics': {},
        'filter_comparison': []
    }
    
    try:
        # 执行搜索
        print("🔍 执行搜索...")
        raw_results = wrapper.raw_results(
            query=query,
            max_results=15,  # 获取更多原始结果用于测试
            search_depth="advanced",
            include_answer=True,
            include_raw_content=False,
            include_images=True,
            include_image_descriptions=True
        )
        
        results = raw_results.get('results', [])
        images = raw_results.get('images', [])
        test_result['raw_results_count'] = len(results)
        
        print(f"原始结果: {len(results)} 页面, {len(images)} 图片")
        
        # 显示原始结果的评分分布
        print("\n📊 原始结果评分分布:")
        for i, result in enumerate(results[:10], 1):  # 只显示前10个
            score = result.get('score', 0)
            title = result.get('title', 'N/A')[:60]
            print(f"  {i:2d}. {score:.3f} - {title}...")
        
        # 测试不同的过滤阈值
        filter_test_cases = [
            {
                "name": "无过滤（原始行为）",
                "min_score_threshold": 0.0,
                "max_page_results": None,
                "max_image_results": None
            },
            {
                "name": "轻度过滤（阈值0.05）",
                "min_score_threshold": 0.05,
                "max_page_results": 10,
                "max_image_results": 5
            },
            {
                "name": "推荐过滤（阈值0.1）",
                "min_score_threshold": 0.1,
                "max_page_results": 10,
                "max_image_results": 5
            },
            {
                "name": "严格过滤（阈值0.2）",
                "min_score_threshold": 0.2,
                "max_page_results": 10,
                "max_image_results": 5
            }
        ]
        
        print("\n🎯 测试不同过滤阈值效果:")
        for test_case in filter_test_cases:
            print(f"\n--- {test_case['name']} ---")
            
            # 应用过滤
            if test_case['max_page_results'] is None:
                # 原始行为：不使用新的过滤参数
                filtered_results = wrapper.clean_results_with_images(raw_results)
            else:
                filtered_results = wrapper.clean_results_with_images(
                    raw_results,
                    min_score_threshold=test_case['min_score_threshold'],
                    max_page_results=test_case['max_page_results'],
                    max_image_results=test_case['max_image_results']
                )
            
            # 统计结果
            page_results = [r for r in filtered_results if r.get('type') == 'page']
            image_results = [r for r in filtered_results if r.get('type') == 'image']
            
            filter_result = {
                'test_case': test_case['name'],
                'threshold': test_case['min_score_threshold'],
                'total_results': len(filtered_results),
                'page_results': len(page_results),
                'image_results': len(image_results)
            }
            
            if page_results:
                scores = [r.get('score', 0) for r in page_results]
                filter_result.update({
                    'min_score': min(scores),
                    'max_score': max(scores),
                    'avg_score': sum(scores) / len(scores)
                })
                
                print(f"  结果数量: {len(page_results)} 页面, {len(image_results)} 图片")
                print(f"  评分范围: {filter_result['min_score']:.3f} - {filter_result['max_score']:.3f}")
                print(f"  平均评分: {filter_result['avg_score']:.3f}")
            else:
                filter_result.update({
                    'min_score': 0,
                    'max_score': 0,
                    'avg_score': 0
                })
                print(f"  结果数量: 0 页面, {len(image_results)} 图片")
                print(f"  ⚠️  没有页面结果通过过滤")
            
            test_result['filter_comparison'].append(filter_result)
        
        # 使用推荐设置进行URL验证
        print("\n🔗 验证URL真实性（使用推荐过滤设置）...")
        recommended_filtered = wrapper.clean_results_with_images(
            raw_results,
            min_score_threshold=0.1,
            max_page_results=10,
            max_image_results=5
        )
        
        page_results = [r for r in recommended_filtered if r.get('type') == 'page']
        test_result['filtered_results'] = page_results
        
        if page_results:
            print(f"验证 {len(page_results)} 个过滤后的URL...")
            
            valid_urls = 0
            accessible_urls = 0
            
            for i, result in enumerate(page_results, 1):
                url = result.get('url', '')
                title = result.get('title', 'N/A')
                score = result.get('score', 0)
                
                print(f"\n{i}. {title[:60]}...")
                print(f"   URL: {url}")
                print(f"   评分: {score:.3f}")
                print(f"   正在验证...")
                
                validation = validate_url(url)
                validation['title'] = title
                validation['score'] = score
                test_result['url_validation'].append(validation)
                
                if validation['valid']:
                    valid_urls += 1
                    print(f"   ✅ URL格式有效")
                    
                    if validation['accessible']:
                        accessible_urls += 1
                        print(f"   ✅ 可访问 (状态码: {validation['status_code']})")
                    else:
                        print(f"   ❌ 不可访问 (状态码: {validation['status_code']})")
                else:
                    print(f"   ❌ URL格式无效: {validation['error']}")
                    
                if validation['error'] and validation['valid']:
                    print(f"   ⚠️  访问错误: {validation['error']}")
            
            # 计算质量指标
            test_result['quality_metrics'] = {
                'total_urls': len(page_results),
                'valid_urls': valid_urls,
                'accessible_urls': accessible_urls,
                'validity_rate': (valid_urls / len(page_results)) * 100,
                'accessibility_rate': (accessible_urls / len(page_results)) * 100,
                'avg_score': sum(r.get('score', 0) for r in page_results) / len(page_results)
            }
            
            print(f"\n📈 URL质量统计:")
            print(f"  总URL数量: {test_result['quality_metrics']['total_urls']}")
            print(f"  格式有效: {valid_urls}/{len(page_results)}")
            print(f"  可访问: {accessible_urls}/{len(page_results)}")
            print(f"  有效率: {test_result['quality_metrics']['validity_rate']:.1f}%")
            print(f"  可访问率: {test_result['quality_metrics']['accessibility_rate']:.1f}%")
            print(f"  平均评分: {test_result['quality_metrics']['avg_score']:.3f}")
        else:
            print("⚠️  过滤后没有页面结果可供验证")
            test_result['quality_metrics'] = {
                'total_urls': 0,
                'valid_urls': 0,
                'accessible_urls': 0,
                'validity_rate': 0,
                'accessibility_rate': 0,
                'avg_score': 0
            }
        
        return test_result
        
    except Exception as e:
        print(f"❌ 测试过程中出错: {e}")
        import traceback
        traceback.print_exc()
        test_result['error'] = str(e)
        return test_result


def run_comprehensive_test():
    """
    运行综合测试
    """
    print("=" * 100)
    print("🔍 Tavily搜索引擎综合测试")
    print("测试内容: 搜索结果质量 + URL真实性验证")
    print("=" * 100)
    
    # 检查配置
    print(f"当前配置的搜索引擎: {SELECTED_SEARCH_ENGINE}")
    print(f"TAVILY_API_KEY是否配置: {'是' if os.getenv('TAVILY_API_KEY') else '否'}")
    
    # 检查API密钥
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("❌ TAVILY_API_KEY 环境变量未设置")
        return False
    
    # 创建搜索包装器
    wrapper = EnhancedTavilySearchAPIWrapper(
        tavily_api_key=api_key
    )
    
    # 测试查询列表
    test_queries = [
        "双优蛋白粉片 市场规模 增长趋势 竞争对手",
        "人工智能 机器学习 深度学习 应用场景",
        "新能源汽车 市场分析 发展趋势"
    ]
    
    all_test_results = []
    
    # 执行每个查询的测试
    for i, query in enumerate(test_queries, 1):
        print(f"\n\n{'='*100}")
        print(f"执行测试 {i}/{len(test_queries)}")
        print(f"{'='*100}")
        
        test_result = test_search_quality_and_urls(query, wrapper)
        all_test_results.append(test_result)
    
    # 生成综合报告
    print(f"\n\n{'='*100}")
    print("📊 综合测试报告")
    print(f"{'='*100}")
    
    total_urls = 0
    total_valid = 0
    total_accessible = 0
    total_avg_score = 0
    valid_tests = 0
    
    for i, result in enumerate(all_test_results, 1):
        print(f"\n--- 测试 {i}: {result['query']} ---")
        
        if 'error' in result:
            print(f"❌ 测试失败: {result['error']}")
            continue
            
        metrics = result['quality_metrics']
        print(f"原始结果数量: {result['raw_results_count']}")
        print(f"过滤后URL数量: {metrics['total_urls']}")
        print(f"URL有效率: {metrics['validity_rate']:.1f}%")
        print(f"URL可访问率: {metrics['accessibility_rate']:.1f}%")
        print(f"平均评分: {metrics['avg_score']:.3f}")
        
        # 累计统计
        total_urls += metrics['total_urls']
        total_valid += metrics['valid_urls']
        total_accessible += metrics['accessible_urls']
        total_avg_score += metrics['avg_score']
        valid_tests += 1
        
        # 显示过滤效果对比
        print("\n过滤效果对比:")
        for filter_result in result['filter_comparison']:
            print(f"  {filter_result['test_case']}: {filter_result['page_results']} 页面")
    
    # 总体统计
    if valid_tests > 0:
        print(f"\n{'='*60}")
        print("🎯 总体统计")
        print(f"{'='*60}")
        print(f"测试查询数量: {valid_tests}")
        print(f"总URL数量: {total_urls}")
        print(f"总体有效率: {(total_valid/total_urls)*100:.1f}%" if total_urls > 0 else "总体有效率: N/A")
        print(f"总体可访问率: {(total_accessible/total_urls)*100:.1f}%" if total_urls > 0 else "总体可访问率: N/A")
        print(f"平均评分: {total_avg_score/valid_tests:.3f}")
        
        print(f"\n🎯 推荐配置:")
        print(f"  - 评分阈值: 0.1 (过滤掉明显不相关的结果)")
        print(f"  - 页面结果限制: 10 (与官方API保持一致)")
        print(f"  - 图片结果限制: 5 (合理的图片数量)")
    
    # 保存详细结果
    output_file = '/home/admin1/work/deer-flow/integrated_tavily_test_results.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump({
            "test_summary": {
                "timestamp": datetime.now().isoformat(),
                "total_queries": len(test_queries),
                "successful_tests": valid_tests,
                "total_urls_tested": total_urls,
                "overall_validity_rate": (total_valid/total_urls)*100 if total_urls > 0 else 0,
                "overall_accessibility_rate": (total_accessible/total_urls)*100 if total_urls > 0 else 0,
                "average_score": total_avg_score/valid_tests if valid_tests > 0 else 0
            },
            "detailed_results": all_test_results
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n💾 详细测试结果已保存到: {output_file}")
    
    return True


def main():
    """
    主函数
    """
    try:
        success = run_comprehensive_test()
        if success:
            print("\n✅ 综合测试完成")
        else:
            print("\n❌ 测试失败")
            return 1
    except KeyboardInterrupt:
        print("\n⚠️  测试被用户中断")
        return 1
    except Exception as e:
        print(f"\n❌ 测试过程中发生未预期的错误: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())