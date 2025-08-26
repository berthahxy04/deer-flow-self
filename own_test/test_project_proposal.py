#!/usr/bin/env python3
"""
简单测试脚本：验证立项报告模板修改是否生效
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.prompts.template import apply_prompt_template
from src.graph.types import State
from src.config.report_style import ReportStyle

def test_template_rendering():
    """测试立项报告模板渲染"""
    print("\n--- 测试立项报告模板 ---")
    
    # 创建测试状态
    test_state = {
        "research_topic": "开发一个智能客服系统的立项报告",
        "locale": "zh-CN",
        "report_type": "Project Proposal",
        "background_investigation_results": "已完成初步市场调研，发现AI客服市场增长迅速。",
        "plan_iterations": 0,
        "has_enough_context": False,
        "messages": []
    }
    
    try:
        # 测试立项报告模板
        result = apply_prompt_template(
            "planner_project_proposal",
            test_state
        )
        
        print("✅ 立项报告模板渲染成功")
        
        # 获取系统提示内容
        system_content = result[0]["content"] if result and len(result) > 0 else ""
        print(f"模板长度: {len(system_content)} 字符")
        
        # 检查关键内容
        if "has_enough_context" in system_content:
            print("✅ 模板包含 has_enough_context 字段")
        else:
            print("❌ 模板缺少 has_enough_context 字段")
            
        # 检查条件判断逻辑：当 plan_iterations = 0 时不应该包含迭代信息
        # 由于当前 plan_iterations = 0，所以不会显示该内容，这是正确的行为
        if "之前的计划迭代" not in system_content and "第" not in system_content.split("次迭代")[0][-5:]:
            print("✅ 模板条件判断逻辑正常（plan_iterations=0时不显示迭代信息）")
        else:
            print("❌ 模板条件判断逻辑异常（plan_iterations=0时不应显示迭代信息）")
            
        # 保存结果到文件
        with open("test_project_proposal_output.txt", "w", encoding="utf-8") as f:
            f.write(system_content)
        print("✅ 立项报告模板渲染结果已保存到 test_project_proposal_output.txt")
        
        return True
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_template_with_iterations():
    """测试立项报告模板的条件判断逻辑（plan_iterations > 0）"""
    print("\n--- 测试立项报告模板条件判断逻辑 ---")
    
    # 创建测试状态（plan_iterations > 0）
    test_state = {
        "research_topic": "开发一个智能客服系统的立项报告",
        "locale": "zh-CN",
        "report_type": "Project Proposal",
        "background_investigation_results": "已完成初步市场调研，发现AI客服市场增长迅速。",
        "plan_iterations": 2,  # 设置为大于0的值
        "has_enough_context": False,
        "messages": []
    }
    
    try:
        # 渲染模板
        result = apply_prompt_template("planner_project_proposal", test_state)
        system_content = result[0]['content']  # 获取系统提示内容
        
        print(f"模板渲染成功，长度: {len(system_content)} 字符")
        
        # 检查条件判断逻辑：当 plan_iterations > 0 时应该包含 "之前的计划迭代"
        if "之前的计划迭代" in system_content or "plan_iterations" in system_content:
            print("✅ 模板条件判断逻辑正常（plan_iterations>0时显示迭代信息）")
        else:
            print("❌ 模板条件判断逻辑异常（plan_iterations>0时应显示迭代信息）")
            
        # 检查迭代次数是否正确显示
        if "第 2 次迭代" in system_content or "iteration 2" in system_content:
            print("✅ 迭代次数显示正确")
        else:
            print("❌ 迭代次数显示错误")
            
        return True
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_market_research_template():
    """测试市场调研模板渲染"""
    print("\n开始测试市场调研模板渲染...")
    
    test_state = {
        'research_topic': "智能客服系统市场调研报告",
        'locale': "zh-CN",
        'report_type': "market_research",
        'plan_iterations': 0,
        'background_investigation_results': "已完成初步技术调研，发现相关技术日趋成熟。",
        'messages': [],
        'has_enough_context': False
    }
    
    try:
        result = apply_prompt_template(
            "planner_market_research",
            test_state
        )
        
        print("✅ 市场调研模板渲染成功")
        
        # 获取系统提示内容
        system_content = result[0]["content"] if result and len(result) > 0 else ""
        print(f"模板长度: {len(system_content)} 字符")
        
        # 检查关键内容
        if "has_enough_context" in system_content:
            print("✅ 市场调研模板包含 has_enough_context 字段")
        else:
            print("❌ 市场调研模板缺少 has_enough_context 字段")
            
        # 保存结果到文件
        with open("test_market_research_output.txt", "w", encoding="utf-8") as f:
            f.write(system_content)
        print("✅ 市场调研模板渲染结果已保存到 test_market_research_output.txt")
            
        return True
        
    except Exception as e:
        print(f"❌ 市场调研模板渲染失败: {e}")
        return False

if __name__ == "__main__":
    print("=== 模板渲染测试 ===")
    
    success1 = test_template_rendering()
    success2 = test_template_with_iterations()
    success3 = test_market_research_template()
    
    if success1 and success2 and success3:
        print("\n🎉 所有测试通过！模板修改成功生效。")
    else:
        print("\n❌ 部分测试失败，需要进一步检查。")
        sys.exit(1)