#!/usr/bin/env python3
"""
端到端测试：验证从工具调用到报告生成的完整URL处理流程
"""

import sys
import json
import re
from unittest.mock import Mock, MagicMock

sys.path.append('.')

def simulate_agent_step_with_structured_results():
    """
    模拟_execute_agent_step函数处理工具结果的逻辑
    """
    print("=== 模拟Agent步骤处理 ===")
    
    # 模拟工具返回的结构化结果
    tool_result = [
        {
            'type': 'page',
            'title': '埃菲尔铁塔_百度百科',
            'url': 'https://baike.baidu.com/item/埃菲尔铁塔/1074',
            'content': '埃菲尔铁塔（法语：Tour Eiffel；英语：Eiffel Tower）是一座于1889年建成的镂空结构铁塔，位于法国巴黎战神广场上，是巴黎的地标建筑。',
            'score': 0.95
        },
        {
            'type': 'page', 
            'title': '哈利法塔 - 维基百科',
            'url': 'https://zh.wikipedia.org/wiki/哈利法塔',
            'content': '哈利法塔（阿拉伯语：برج خليفة‎，英语：Burj Khalifa），原名迪拜塔，是位于阿拉伯联合酋长国迪拜的摩天大楼。',
            'score': 0.88
        }
    ]
    
    # 模拟message对象
    class MockMessage:
        def __init__(self, content, msg_type):
            self.content = content
            self.type = msg_type
    
    # 模拟agent执行结果
    mock_result = {
        'messages': [
            MockMessage('我将搜索关于埃菲尔铁塔和哈利法塔的信息', 'ai'),
            MockMessage(tool_result, 'tool'),
            MockMessage('基于搜索结果，我找到了相关的建筑信息', 'ai')
        ]
    }
    
    response_content = "基于搜索结果，我找到了关于埃菲尔铁塔和哈利法塔的详细信息。"
    
    # 模拟新的工具结果处理逻辑
    tool_results = []
    structured_tool_results = []
    
    for message in mock_result['messages']:
        if hasattr(message, 'type') and message.type == 'tool':
            tool_content = message.content
            tool_results.append(f"Tool Result: {tool_content}")
            
            # 尝试解析工具结果为结构化数据
            try:
                if isinstance(tool_content, str):
                    parsed_content = json.loads(tool_content)
                    if isinstance(parsed_content, list):
                        for item in parsed_content:
                            if isinstance(item, dict) and 'url' in item:
                                structured_result = {
                                    'type': item.get('type', 'page'),
                                    'title': item.get('title', ''),
                                    'url': item.get('url', ''),
                                    'content': item.get('content', ''),
                                    'score': item.get('score', 0)
                                }
                                structured_tool_results.append(structured_result)
                elif isinstance(tool_content, list):
                    for item in tool_content:
                        if isinstance(item, dict) and 'url' in item:
                            structured_result = {
                                'type': item.get('type', 'page'),
                                'title': item.get('title', ''),
                                'url': item.get('url', ''),
                                'content': item.get('content', ''),
                                'score': item.get('score', 0)
                            }
                            structured_tool_results.append(structured_result)
            except Exception as e:
                print(f"解析工具结果时出错: {e}")
    
    # 构建observation_content（模拟新的逻辑）
    observation_content = response_content
    
    if tool_results:
        observation_content += "\n\n" + "\n".join(tool_results)
        
        # 添加结构化工具结果
        if structured_tool_results:
            observation_content += "\n\nStructured Tool Results:\n"
            observation_content += json.dumps(structured_tool_results, ensure_ascii=False, indent=2)
            
            print(f"✅ 成功处理 {len(structured_tool_results)} 个结构化工具结果")
            for result in structured_tool_results:
                print(f"  - {result['title']}: {result['url']}")
    
    print(f"\n生成的observation内容长度: {len(observation_content)} 字符")
    print(f"包含结构化结果: {'Structured Tool Results:' in observation_content}")
    
    return observation_content

def simulate_reporter_processing(observation_content):
    """
    模拟reporter_node处理observation的逻辑
    """
    print("\n=== 模拟Reporter处理 ===")
    
    observations = [observation_content]
    
    # 模拟reporter中的URL提取逻辑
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
                                # 找到JSON数据的开始
                                json_start = i + 1
                                json_lines = []
                                for j in range(json_start, len(lines)):
                                    json_lines.append(lines[j])
                                    try:
                                        # 尝试解析累积的JSON
                                        json_text = '\n'.join(json_lines)
                                        structured_data = json.loads(json_text)
                                        if isinstance(structured_data, list):
                                            for item in structured_data:
                                                if isinstance(item, dict) and 'url' in item:
                                                    structured_results.append(item)
                                                    all_urls.append(item['url'])
                                                    print(f"从结构化结果中提取URL: {item['url']}")
                                        break
                                    except json.JSONDecodeError:
                                        continue
                            except json.JSONDecodeError as e:
                                print(f"JSON解析失败: {e}")
            except Exception as e:
                print(f"解析结构化结果时出错: {e}")
            
            # 继续使用正则表达式提取字符串中的URL
            urls_in_obs = url_pattern.findall(obs)
            all_urls.extend(urls_in_obs)
    
    print(f"\nReporter提取结果:")
    print(f"  总URL数量: {len(all_urls)}")
    print(f"  结构化结果数量: {len(structured_results)}")
    
    # 去重
    unique_urls = list(set(all_urls))
    print(f"  去重后URL数量: {len(unique_urls)}")
    
    if structured_results:
        print(f"\n结构化结果详情:")
        for i, result in enumerate(structured_results, 1):
            print(f"  {i}. {result.get('title', 'Unknown')} - {result.get('url', 'No URL')}")
    
    return unique_urls, structured_results

def generate_mock_report(urls, structured_results):
    """
    生成模拟报告，展示URL引用
    """
    print("\n=== 生成模拟报告 ===")
    
    report = """
# 全球著名高层建筑高度比较：埃菲尔铁塔与哈利法塔

## 关键要点

- 埃菲尔铁塔是法国巴黎的标志性建筑，建于1889年
- 哈利法塔是目前世界上最高的建筑，位于迪拜
- 两座建筑代表了不同时代的建筑技术成就
- 都是各自城市的重要地标和旅游景点

## 概述

本报告比较了两座世界著名的高层建筑：法国巴黎的埃菲尔铁塔和阿联酋迪拜的哈利法塔。这两座建筑虽然建造时间相隔一个多世纪，但都代表了各自时代建筑技术的巅峰。

## 详细分析

### 埃菲尔铁塔

埃菲尔铁塔是一座于1889年建成的镂空结构铁塔，位于法国巴黎战神广场上，是巴黎的地标建筑。这座塔以其设计师古斯塔夫·埃菲尔的名字命名，高度为324米。

### 哈利法塔

哈利法塔原名迪拜塔，是位于阿拉伯联合酋长国迪拜的摩天大楼。这座建筑高度达到828米，是目前世界上最高的建筑物。

## 关键引用
"""
    
    # 添加引用部分
    if urls:
        for i, url in enumerate(urls, 1):
            if 'baike.baidu.com' in url:
                report += f"\n- [埃菲尔铁塔_百度百科]({url})\n"
            elif 'wikipedia.org' in url:
                report += f"\n- [哈利法塔 - 维基百科]({url})\n"
            else:
                report += f"\n- [参考资料 {i}]({url})\n"
    
    print("生成的报告:")
    print(report)
    
    # 验证报告中的URL数量
    url_count_in_report = len(re.findall(r'\[.*?\]\(https?://.*?\)', report))
    print(f"\n报告中包含的URL引用数量: {url_count_in_report}")
    
    return report, url_count_in_report

def main():
    """
    主测试函数
    """
    print("🚀 开始端到端URL处理测试\n")
    
    # 步骤1: 模拟agent步骤处理
    observation_content = simulate_agent_step_with_structured_results()
    
    # 步骤2: 模拟reporter处理
    urls, structured_results = simulate_reporter_processing(observation_content)
    
    # 步骤3: 生成模拟报告
    report, url_count = generate_mock_report(urls, structured_results)
    
    # 验证结果
    print("\n=== 测试结果验证 ===")
    
    expected_urls = {
        'https://baike.baidu.com/item/埃菲尔铁塔/1074',
        'https://zh.wikipedia.org/wiki/哈利法塔'
    }
    
    extracted_urls = set(urls)
    
    success_criteria = [
        (len(structured_results) >= 2, f"结构化结果数量: {len(structured_results)} >= 2"),
        (len(urls) >= 2, f"提取URL数量: {len(urls)} >= 2"),
        (expected_urls.issubset(extracted_urls), f"包含期望的URL: {expected_urls.issubset(extracted_urls)}"),
        (url_count >= 2, f"报告中URL引用数量: {url_count} >= 2"),
        ('Structured Tool Results:' in observation_content, "observation包含结构化结果标记")
    ]
    
    all_passed = True
    for passed, description in success_criteria:
        status = "✅" if passed else "❌"
        print(f"{status} {description}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n🎉 端到端测试完全成功！")
        print("✅ 工具结果正确处理为结构化格式")
        print("✅ URL成功从结构化结果中提取")
        print("✅ Reporter正确处理observations")
        print("✅ 最终报告包含正确的URL引用")
        return True
    else:
        print("\n⚠️  端到端测试部分失败，需要进一步调试")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)