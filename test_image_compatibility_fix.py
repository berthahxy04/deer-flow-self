#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试图片兼容性修复
验证parse_markdown_to_message_content函数能正确处理Tavily图片结果
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.graph.nodes import parse_markdown_to_message_content

def test_tavily_image_compatibility():
    """
    测试Tavily图片结果的兼容性处理
    """
    print("=" * 60)
    print("测试Tavily图片结果兼容性处理")
    print("=" * 60)
    
    # 模拟Tavily搜索返回的图片结果（问题格式）
    tavily_image_results = [
        {
            "type": "image",
            "image_url": "https://example.com/image1.jpg",
            "image_description": "示例图片1",
            "is_accessible": True,
            "status_info": "可访问",
            "response_time": 0.5
        },
        {
            "type": "image",
            "image_url": "https://example.com/image2.png",
            "image_description": "示例图片2",
            "is_accessible": False,
            "status_info": "不可访问",
            "response_time": 2.0
        }
    ]
    
    print("输入的Tavily图片结果:")
    for i, result in enumerate(tavily_image_results, 1):
        print(f"  图片{i}: {result}")
    
    # 测试转换
    converted_content = parse_markdown_to_message_content(tavily_image_results)
    
    print("\n转换后的消息内容:")
    for i, content in enumerate(converted_content, 1):
        print(f"  内容{i}: {content}")
    
    # 验证转换结果
    print("\n验证结果:")
    image_url_count = 0
    text_count = 0
    
    for content in converted_content:
        if content.get("type") == "image_url":
            image_url_count += 1
            print(f"  ✅ 发现image_url类型: {content['image_url']['url']}")
        elif content.get("type") == "text":
            text_count += 1
            print(f"  ✅ 发现text类型: {content['text'][:50]}...")
        elif content.get("type") == "image":
            print(f"  ❌ 仍然存在不兼容的image类型: {content}")
            return False
    
    print(f"\n统计: image_url类型 {image_url_count} 个, text类型 {text_count} 个")
    
    # 检查是否有不兼容的类型
    has_incompatible = any(content.get("type") == "image" for content in converted_content)
    if has_incompatible:
        print("❌ 测试失败: 仍然存在不兼容的image类型")
        return False
    else:
        print("✅ 测试成功: 所有图片都转换为兼容格式")
        return True

def test_markdown_image_parsing():
    """
    测试Markdown图片语法解析（原有功能）
    """
    print("\n" + "=" * 60)
    print("测试Markdown图片语法解析")
    print("=" * 60)
    
    markdown_text = "这是一段包含图片的文本 ![图片1](https://example.com/img1.jpg) 和更多文本 ![图片2](https://example.com/img2.png) 结束。"
    
    print(f"输入的Markdown文本: {markdown_text}")
    
    converted_content = parse_markdown_to_message_content(markdown_text)
    
    print("\n转换后的消息内容:")
    for i, content in enumerate(converted_content, 1):
        print(f"  内容{i}: {content}")
    
    # 验证结果
    image_count = sum(1 for content in converted_content if content.get("type") == "image_url")
    text_count = sum(1 for content in converted_content if content.get("type") == "text")
    
    print(f"\n统计: image_url类型 {image_count} 个, text类型 {text_count} 个")
    
    if image_count == 2 and text_count >= 1:
        print("✅ Markdown解析测试成功")
        return True
    else:
        print("❌ Markdown解析测试失败")
        return False

def test_mixed_content():
    """
    测试混合内容处理
    """
    print("\n" + "=" * 60)
    print("测试混合内容处理")
    print("=" * 60)
    
    mixed_content = [
        {
            "type": "page",
            "title": "示例页面",
            "url": "https://example.com/page",
            "content": "这是页面内容"
        },
        {
            "type": "image",
            "image_url": "https://example.com/mixed.jpg",
            "image_description": "混合内容中的图片"
        }
    ]
    
    print("输入的混合内容:")
    for i, item in enumerate(mixed_content, 1):
        print(f"  项目{i}: {item}")
    
    converted_content = parse_markdown_to_message_content(mixed_content)
    
    print("\n转换后的消息内容:")
    for i, content in enumerate(converted_content, 1):
        print(f"  内容{i}: {content}")
    
    # 验证没有不兼容的image类型
    has_incompatible = any(content.get("type") == "image" for content in converted_content)
    if has_incompatible:
        print("❌ 混合内容测试失败: 仍然存在不兼容的image类型")
        return False
    else:
        print("✅ 混合内容测试成功")
        return True

if __name__ == "__main__":
    print("开始测试图片兼容性修复...")
    
    test1_result = test_tavily_image_compatibility()
    test2_result = test_markdown_image_parsing()
    test3_result = test_mixed_content()
    
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    print(f"Tavily图片兼容性测试: {'✅ 通过' if test1_result else '❌ 失败'}")
    print(f"Markdown解析测试: {'✅ 通过' if test2_result else '❌ 失败'}")
    print(f"混合内容测试: {'✅ 通过' if test3_result else '❌ 失败'}")
    
    if all([test1_result, test2_result, test3_result]):
        print("\n🎉 所有测试通过！图片兼容性修复成功。")
        sys.exit(0)
    else:
        print("\n❌ 部分测试失败，需要进一步检查。")
        sys.exit(1)
