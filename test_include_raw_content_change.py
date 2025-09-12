#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试include_raw_content参数修改后的效果

这个脚本演示了将include_raw_content默认值从True改为False后，
Tavily API返回内容的变化。
"""

import os
import json
from src.tools.tavily_search.tavily_search_results_with_images import TavilySearchWithImages
from src.tools.tavily_search.tavily_search_api_wrapper import EnhancedTavilySearchAPIWrapper


def test_raw_content_difference():
    """测试include_raw_content参数对返回结果的影响"""
    
    # 检查API密钥
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("❌ 请设置TAVILY_API_KEY环境变量")
        return
    
    query = "人工智能发展趋势"
    print(f"🔍 搜索查询: {query}\n")
    
    # 创建API包装器
    wrapper = EnhancedTavilySearchAPIWrapper(tavily_api_key=api_key)
    
    print("=" * 80)
    print("测试1: include_raw_content=True (修改前的行为)")
    print("=" * 80)
    
    try:
        # 测试include_raw_content=True
        raw_results_with_content = wrapper.raw_results(
            query=query,
            max_results=2,
            include_raw_content=True,
            include_answer=True
        )
        
        print(f"✅ 获取到 {len(raw_results_with_content.get('results', []))} 个结果")
        
        # 分析第一个结果的内容大小
        if raw_results_with_content.get('results'):
            first_result = raw_results_with_content['results'][0]
            content_size = len(first_result.get('content', ''))
            raw_content_size = len(first_result.get('raw_content', ''))
            
            print(f"📄 第一个结果分析:")
            print(f"   - 标题: {first_result.get('title', 'N/A')[:50]}...")
            print(f"   - content字段大小: {content_size} 字符")
            print(f"   - raw_content字段大小: {raw_content_size} 字符")
            print(f"   - raw_content是content的 {raw_content_size/content_size:.1f} 倍" if content_size > 0 else "")
            
            # 显示content和raw_content的前100个字符
            print(f"\n📝 content内容预览:")
            print(f"   {first_result.get('content', '')[:100]}...")
            print(f"\n📄 raw_content内容预览:")
            print(f"   {first_result.get('raw_content', '')[:100]}...")
    
    except Exception as e:
        print(f"❌ 测试失败: {e}")
    
    print("\n" + "=" * 80)
    print("测试2: include_raw_content=False (修改后的行为)")
    print("=" * 80)
    
    try:
        # 测试include_raw_content=False
        raw_results_without_content = wrapper.raw_results(
            query=query,
            max_results=2,
            include_raw_content=False,
            include_answer=True
        )
        
        print(f"✅ 获取到 {len(raw_results_without_content.get('results', []))} 个结果")
        
        # 分析第一个结果
        if raw_results_without_content.get('results'):
            first_result = raw_results_without_content['results'][0]
            content_size = len(first_result.get('content', ''))
            has_raw_content = 'raw_content' in first_result
            
            print(f"📄 第一个结果分析:")
            print(f"   - 标题: {first_result.get('title', 'N/A')[:50]}...")
            print(f"   - content字段大小: {content_size} 字符")
            print(f"   - 是否包含raw_content字段: {'是' if has_raw_content else '否'}")
            
            # 显示content内容
            print(f"\n📝 content内容预览:")
            print(f"   {first_result.get('content', '')[:200]}...")
    
    except Exception as e:
        print(f"❌ 测试失败: {e}")
    
    print("\n" + "=" * 80)
    print("测试3: 使用修改后的TavilySearchWithImages类")
    print("=" * 80)
    
    try:
        # 测试修改后的TavilySearchWithImages类
        tool = TavilySearchWithImages()  # 不传入include_raw_content参数，使用默认值
        
        print(f"🔧 TavilySearchWithImages默认配置:")
        print(f"   - include_raw_content: {tool.include_raw_content}")
        print(f"   - max_results: {tool.max_results}")
        
        # 执行搜索
        results = tool._run(query)
        
        print(f"\n✅ 搜索完成，获取到 {len(results)} 个结果")
        
        # 分析结果
        if results:
            first_result = results[0]
            print(f"\n📄 第一个结果分析:")
            print(f"   - 类型: {first_result.get('type', 'N/A')}")
            print(f"   - 标题: {first_result.get('title', 'N/A')[:50]}...")
            print(f"   - 是否包含raw_content: {'是' if 'raw_content' in first_result else '否'}")
            
            if 'content' in first_result:
                content_size = len(first_result['content'])
                print(f"   - content大小: {content_size} 字符")
                print(f"\n📝 content内容预览:")
                print(f"   {first_result['content'][:200]}...")
    
    except Exception as e:
        print(f"❌ 测试失败: {e}")
    
    print("\n" + "=" * 80)
    print("📊 总结")
    print("=" * 80)
    print("🔍 include_raw_content参数的作用:")
    print("   - True: 返回完整的网页HTML内容，数据量大但信息完整")
    print("   - False: 返回Tavily总结后的内容，数据量小但信息精炼")
    print("\n✅ 修改效果:")
    print("   - 默认值从True改为False，减少冗余信息")
    print("   - 返回的是Tavily AI总结后的精炼内容")
    print("   - 显著减少数据传输量和存储空间")
    print("   - 提高响应速度和用户体验")


if __name__ == "__main__":
    test_raw_content_difference()