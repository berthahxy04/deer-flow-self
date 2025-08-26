#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
直接测试Markdown图片解析函数
验证parse_markdown_to_message_content函数是否正确处理图片格式
"""

import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 导入我们修改的函数
from src.graph.nodes import parse_markdown_to_message_content

def test_markdown_parser():
    """
    测试Markdown图片解析函数
    """
    print("开始测试Markdown图片解析函数...")
    
    # 测试用例1：包含图片的Markdown文本
    test_text_1 = """
这是Tesla Model 3的外观设计分析：

![Tesla Model 3前视图](https://example.com/tesla-front.jpg)

Tesla Model 3采用了极简主义设计理念，车身线条流畅。

![Tesla Model 3侧视图](https://example.com/tesla-side.jpg)

车身侧面展现了优雅的轮廓。
"""
    
    # 测试用例2：纯文本（无图片）
    test_text_2 = "这是一段纯文本，没有任何图片。"
    
    # 测试用例3：空文本
    test_text_3 = ""
    
    test_cases = [
        ("包含图片的Markdown", test_text_1),
        ("纯文本", test_text_2),
        ("空文本", test_text_3)
    ]
    
    for case_name, test_text in test_cases:
        print(f"\n=== 测试用例: {case_name} ===")
        print(f"输入文本: {repr(test_text[:100])}{'...' if len(test_text) > 100 else ''}")
        
        try:
            result = parse_markdown_to_message_content(test_text)
            print(f"解析结果类型: {type(result)}")
            
            if isinstance(result, list):
                print(f"结果列表长度: {len(result)}")
                for i, item in enumerate(result):
                    print(f"  项目 {i+1}: {item}")
            else:
                print(f"结果: {result}")
                
            # 验证结果格式
            if isinstance(result, list):
                for item in result:
                    if isinstance(item, dict):
                        if item.get('type') == 'image_url':
                            print(f"  ✅ 发现正确的image_url类型: {item.get('image_url', {}).get('url', 'N/A')}")
                        elif item.get('type') == 'text':
                            print(f"  ✅ 发现文本内容: {item.get('text', 'N/A')[:50]}...")
                        elif item.get('type') == 'image':
                            print(f"  ❌ 发现错误的image类型（应该是image_url）")
                            return False
            
        except Exception as e:
            print(f"  ❌ 解析失败: {str(e)}")
            import traceback
            traceback.print_exc()
            return False
    
    print("\n✅ 所有测试用例通过！Markdown图片解析函数工作正常。")
    return True

if __name__ == "__main__":
    success = test_markdown_parser()
    sys.exit(0 if success else 1)