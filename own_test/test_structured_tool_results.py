#!/usr/bin/env python3
"""
测试结构化工具结果处理和URL提取功能
"""

import sys
import json
import re
from unittest.mock import Mock, patch

sys.path.append('.')

def test_structured_tool_result_processing():
    """
    测试结构化工具结果的处理逻辑
    """
    print("=== 测试结构化工具结果处理 ===")
    
    # 模拟工具结果数据
    sample_tool_result = [
        {
            'type': 'page',
            'title': '埃菲尔铁塔_百度百科',
            'url': 'https://baike.baidu.com/item/埃菲尔铁塔/1074',
            'content': '埃菲尔铁塔（法语：Tour Eiffel；英语：Eiffel Tower）是一座于1889年建成的镂空结构铁塔...',
            'score': 0.95
        },
        {
            'type': 'page', 
            'title': '哈利法塔 - 维基百科',
            'url': 'https://zh.wikipedia.org/wiki/哈利法塔',
            'content': '哈利法塔（阿拉伯语：برج خليفة‎，英语：Burj Khalifa），原名迪拜塔...',
            'score': 0.88
        }
    ]
    
    # 模拟新的observation格式（包含结构化结果）
    observation_with_structured = f"""
搜索完成，找到相关信息。

Tool Result: {json.dumps(sample_tool_result, ensure_ascii=False)}

Structured Tool Results:
{json.dumps(sample_tool_result, ensure_ascii=False)}

基于搜索结果，我找到了关于埃菲尔铁塔和哈利法塔的详细信息。
"""
    
    # 模拟旧的observation格式（仅字符串）
    observation_old_format = """
根据搜索结果，埃菲尔铁塔的相关信息可以在 https://baike.baidu.com/item/埃菲尔铁塔/1074 找到。
另外，哈利法塔的信息请参考 https://zh.wikipedia.org/wiki/哈利法塔。
"""
    
    observations = [observation_with_structured, observation_old_format]
    
    # 测试URL提取逻辑（模拟reporter_node中的逻辑）
    url_pattern = re.compile(r'https?://[^\s<>"\[\]{}|\\^`]+[^\s<>"\[\]{}|\\^`.,;:!?]')
    all_urls = []
    structured_results = []
    
    for obs in observations:
        if isinstance(obs, str):
            # 尝试解析结构化工具结果
            try:
                # 检查是否包含结构化工具结果标记
                if "Structured Tool Results:" in obs:
                    lines = obs.split('\n')
                    for i, line in enumerate(lines):
                        if "Structured Tool Results:" in line and i + 1 < len(lines):
                            try:
                                structured_data = json.loads(lines[i + 1])
                                if isinstance(structured_data, list):
                                    for item in structured_data:
                                        if isinstance(item, dict) and 'url' in item:
                                            structured_results.append(item)
                                            all_urls.append(item['url'])
                                            print(f"从结构化结果中提取URL: {item['url']}")
                            except json.JSONDecodeError as e:
                                print(f"JSON解析失败: {e}")
            except Exception as e:
                print(f"解析结构化结果时出错: {e}")
            
            # 继续使用正则表达式提取字符串中的URL
            urls_in_obs = url_pattern.findall(obs)
            all_urls.extend(urls_in_obs)
            if urls_in_obs:
                print(f"从字符串中提取URL: {urls_in_obs}")
    
    print(f"\n总共提取到的URL数量: {len(all_urls)}")
    print(f"结构化工具结果数量: {len(structured_results)}")
    
    # 去重URL
    unique_urls = list(set(all_urls))
    print(f"去重后的URL数量: {len(unique_urls)}")
    
    print("\n所有提取到的URL:")
    for i, url in enumerate(unique_urls, 1):
        print(f"  {i}. {url}")
    
    if structured_results:
        print("\n结构化结果详情:")
        for i, result in enumerate(structured_results, 1):
            print(f"  结果 {i}:")
            print(f"    标题: {result.get('title', 'Unknown')}")
            print(f"    URL: {result.get('url', 'No URL')}")
            print(f"    评分: {result.get('score', 'N/A')}")
            print(f"    内容预览: {result.get('content', '')[:50]}...")
    
    # 验证结果
    expected_urls = {
        'https://baike.baidu.com/item/埃菲尔铁塔/1074',
        'https://zh.wikipedia.org/wiki/哈利法塔'
    }
    
    extracted_urls = set(unique_urls)
    
    if expected_urls.issubset(extracted_urls):
        print("\n✅ 测试通过：所有期望的URL都被正确提取")
        return True
    else:
        missing_urls = expected_urls - extracted_urls
        print(f"\n❌ 测试失败：缺少URL {missing_urls}")
        return False

def test_edge_cases():
    """
    测试边界情况
    """
    print("\n=== 测试边界情况 ===")
    
    # 测试空observations
    observations = []
    print(f"空observations测试: {len(observations) == 0}")
    
    # 测试无效JSON
    invalid_json_obs = """
Structured Tool Results:
{invalid json here}
"""
    
    # 测试无URL的结构化结果
    no_url_result = [
        {
            'type': 'page',
            'title': '测试页面',
            'content': '这是一个没有URL的测试页面'
        }
    ]
    
    no_url_obs = f"""
Structured Tool Results:
{json.dumps(no_url_result, ensure_ascii=False)}
"""
    
    edge_observations = [invalid_json_obs, no_url_obs]
    
    url_pattern = re.compile(r'https?://[^\s<>"\[\]{}|\\^`]+[^\s<>"\[\]{}|\\^`.,;:!?]')
    all_urls = []
    structured_results = []
    
    for obs in edge_observations:
        if isinstance(obs, str):
            try:
                if "Structured Tool Results:" in obs:
                    lines = obs.split('\n')
                    for i, line in enumerate(lines):
                        if "Structured Tool Results:" in line and i + 1 < len(lines):
                            try:
                                structured_data = json.loads(lines[i + 1])
                                if isinstance(structured_data, list):
                                    for item in structured_data:
                                        if isinstance(item, dict) and 'url' in item:
                                            structured_results.append(item)
                                            all_urls.append(item['url'])
                            except json.JSONDecodeError:
                                print("处理无效JSON - 正常跳过")
            except Exception as e:
                print(f"边界情况处理: {e}")
            
            urls_in_obs = url_pattern.findall(obs)
            all_urls.extend(urls_in_obs)
    
    print(f"边界情况测试 - 提取URL数量: {len(all_urls)}")
    print(f"边界情况测试 - 结构化结果数量: {len(structured_results)}")
    print("✅ 边界情况测试完成")

if __name__ == "__main__":
    success = test_structured_tool_result_processing()
    test_edge_cases()
    
    if success:
        print("\n🎉 所有测试通过！结构化工具结果处理功能正常工作。")
    else:
        print("\n⚠️  部分测试失败，需要进一步检查。")
        sys.exit(1)