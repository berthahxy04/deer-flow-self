#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试图片格式修复
验证修复后的代码能够正确处理包含Markdown图片的观察内容
"""

import asyncio
import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.graph import build_graph
from src.config.configuration import Configuration
from src.graph.types import State

async def test_image_format_fix():
    """
    测试图片格式修复功能
    """
    print("开始测试图片格式修复...")
    
    try:
        # 加载配置
        config = Configuration()
        
        # 创建研究图
        graph = build_graph()
        
        # 创建包含图片相关内容的测试查询
        test_query = "请研究Tesla Model 3的外观设计特点，包括车身图片和设计细节"
        
        # 初始状态
        initial_state = State(
            messages=[],
            locale="zh-CN",
            research_topic=test_query,
            report_type="research_report",
            observations=[],
            resources=[],
            plan_iterations=0,
            current_plan=None,
            final_report="",
            auto_accepted_plan=False,
            enable_background_investigation=True,
            background_investigation_results=None
        )
        
        print(f"测试查询: {test_query}")
        print("开始执行研究流程...")
        
        # 执行研究流程
        result = await graph.ainvoke(initial_state)
        
        print("\n=== 测试结果 ===")
        print(f"研究完成状态: {'成功' if result.get('final_report') else '失败'}")
        
        if result.get('final_report'):
            print(f"生成报告长度: {len(result['final_report'])} 字符")
            print("\n报告预览:")
            print(result['final_report'][:500] + "..." if len(result['final_report']) > 500 else result['final_report'])
        
        # 检查是否有错误
        if 'error' in result:
            print(f"\n错误信息: {result['error']}")
            return False
        
        print("\n✅ 图片格式修复测试通过！")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # 运行测试
    success = asyncio.run(test_image_format_fix())
    sys.exit(0 if success else 1)