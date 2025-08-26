#!/usr/bin/env python3
"""
测试修复后的parse_markdown_to_message_content函数
"""

import sys
sys.path.append('/home/admin1/work/deer-flow')

from src.graph.nodes import parse_markdown_to_message_content

def test_parse_markdown_to_message_content():
    """测试parse_markdown_to_message_content函数的各种情况"""
    
    print("测试1: 包含图片的Markdown文本")
    text1 = "这是一些文本 ![图片](https://example.com/image.jpg) 更多文本"
    result1 = parse_markdown_to_message_content(text1)
    print(f"输入: {text1}")
    print(f"输出: {result1}")
    print(f"类型检查: {[item['type'] for item in result1]}")
    print()
    
    print("测试2: 纯文本")
    text2 = "这是纯文本，没有图片"
    result2 = parse_markdown_to_message_content(text2)
    print(f"输入: {text2}")
    print(f"输出: {result2}")
    print(f"类型检查: {[item['type'] for item in result2]}")
    print()
    
    print("测试3: 空文本")
    text3 = ""
    result3 = parse_markdown_to_message_content(text3)
    print(f"输入: '{text3}'")
    print(f"输出: {result3}")
    print(f"类型检查: {[item['type'] for item in result3]}")
    print()
    
    print("测试4: 只有空格的文本")
    text4 = "   \n\t   "
    result4 = parse_markdown_to_message_content(text4)
    print(f"输入: '{text4}'")
    print(f"输出: {result4}")
    print(f"类型检查: {[item['type'] for item in result4]}")
    print()
    
    print("测试5: 多个图片")
    text5 = "文本1 ![图片1](https://example.com/1.jpg) 文本2 ![图片2](https://example.com/2.jpg) 文本3"
    result5 = parse_markdown_to_message_content(text5)
    print(f"输入: {text5}")
    print(f"输出: {result5}")
    print(f"类型检查: {[item['type'] for item in result5]}")
    print()
    
    print("测试6: 空URL的图片")
    text6 = "文本 ![图片]() 更多文本"
    result6 = parse_markdown_to_message_content(text6)
    print(f"输入: {text6}")
    print(f"输出: {result6}")
    print(f"类型检查: {[item['type'] for item in result6]}")
    print()
    
    # 验证所有结果都不包含错误的'image'类型
    all_results = [result1, result2, result3, result4, result5, result6]
    has_invalid_type = False
    
    for i, result in enumerate(all_results, 1):
        for item in result:
            if item.get('type') == 'image':
                print(f"❌ 测试{i}失败: 发现无效的'image'类型")
                has_invalid_type = True
            elif item.get('type') not in ['text', 'image_url']:
                print(f"❌ 测试{i}失败: 发现未知类型 '{item.get('type')}'")
                has_invalid_type = True
    
    if not has_invalid_type:
        print("✅ 所有测试通过！没有发现无效的'image'类型")
    else:
        print("❌ 测试失败！发现了无效的类型")
        return False
    
    return True

if __name__ == "__main__":
    print("开始测试修复后的parse_markdown_to_message_content函数...")
    print("=" * 60)
    
    success = test_parse_markdown_to_message_content()
    
    print("=" * 60)
    if success:
        print("✅ 所有测试通过！parse_markdown_to_message_content函数修复成功")
    else:
        print("❌ 测试失败！需要进一步修复")