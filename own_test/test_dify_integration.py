#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dify知识库集成测试脚本

使用说明：
1. 确保已在.env文件中配置了Dify相关参数
2. 运行此脚本测试Dify知识库集成是否正常工作
3. 脚本会测试知识库列表获取和文档检索功能

注意：
- 根据Dify官方文档，检索API需要指定具体的知识库ID
- 本测试脚本已根据官方API文档进行了更新
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from dotenv import load_dotenv
from src.rag.dify import DifyProvider
from src.rag.retriever import Resource

def test_dify_integration():
    """
    测试Dify知识库集成功能
    """
    print("=== Dify知识库集成测试 ===")
    print("基于Dify官方API文档的集成测试")
    
    # 加载环境变量
    load_dotenv()
    
    # 检查必需的环境变量
    required_vars = ["DIFY_API_URL", "DIFY_API_KEY"]
    missing_vars = []
    
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        print(f"❌ 缺少必需的环境变量: {', '.join(missing_vars)}")
        print("请在.env文件中配置这些变量")
        print("\n配置示例:")
        print("DIFY_API_URL=https://api.dify.ai")
        print("DIFY_API_KEY=your_api_key_here")
        return False
    
    try:
        # 初始化Dify提供商
        print("\n1. 初始化DifyProvider...")
        dify = DifyProvider()
        print(f"✅ DifyProvider初始化成功")
        print(f"   API URL: {dify.api_url}")
        print(f"   检索大小: {dify.retrieval_size}")
        print(f"   分数阈值: {dify.score_threshold}")
        if dify.rerank_model:
            print(f"   重排模型: {dify.rerank_model}")
        
        # 测试知识库列表获取
        print("\n2. 测试知识库列表获取...")
        print("   调用API: GET /v1/datasets")
        resources = dify.list_resources()
        print(f"✅ 成功获取到 {len(resources)} 个知识库")
        
        if resources:
            print("   知识库列表:")
            for i, resource in enumerate(resources[:5], 1):  # 只显示前5个
                print(f"   {i}. {resource.title} ({resource.uri})")
                if resource.description:
                    print(f"      描述: {resource.description}")
            
            if len(resources) > 5:
                print(f"   ... 还有 {len(resources) - 5} 个知识库")
        else:
            print("   ⚠️ 没有找到任何知识库")
            print("   这可能是因为:")
            print("   - 账户下确实没有知识库")
            print("   - API Key权限不足")
            print("   - API URL配置错误")
            return True  # 这不算错误，可能确实没有知识库
        
        # 测试文档检索
        print("\n3. 测试文档检索...")
        test_query = "甜菜碱的理化性质"
        
        if resources:
            # 使用第二个知识库进行测试（产品原料相关）
            test_resources = [resources[1]] if len(resources) > 1 else [resources[0]]
            dataset_id = dify._parse_dataset_id(test_resources[0].uri)
            print(f"   使用知识库: {test_resources[0].title}")
            print(f"   知识库ID: {dataset_id}")
            print(f"   查询内容: {test_query}")
            print(f"   调用API: POST /v1/datasets/{dataset_id}/retrieve")
            
            documents = dify.query_relevant_documents(test_query, test_resources)
            print(f"✅ 成功检索到 {len(documents)} 个相关文档")
            
            if documents:
                print("   检索结果:")
                for i, doc in enumerate(documents[:3], 1):  # 只显示前3个
                    print(f"   {i}. {doc.title} (ID: {doc.id})")
                    if doc.chunks:
                        chunk = doc.chunks[0]
                        content_preview = chunk.content[:100] + "..." if len(chunk.content) > 100 else chunk.content
                        print(f"      内容预览: {content_preview}")
                        print(f"      相似度分数: {chunk.similarity:.4f}")
                
                if len(documents) > 3:
                    print(f"   ... 还有 {len(documents) - 3} 个文档")
            else:
                print("   ⚠️ 没有找到相关文档")
                print("   这可能是因为:")
                print("   - 知识库中没有与查询相关的内容")
                print("   - 分数阈值设置过高")
                print("   - 知识库尚未完成索引")
        else:
            print("   ⚠️ 跳过文档检索测试（没有可用的知识库）")
        
        # 测试空资源列表的情况
        print("\n4. 测试空资源列表检索...")
        empty_documents = dify.query_relevant_documents(test_query, [])
        print(f"✅ 空资源列表检索返回 {len(empty_documents)} 个文档（预期为0）")
        
        print("\n🎉 Dify知识库集成测试完成！")
        print("\n集成说明:")
        print("- 已根据Dify官方API文档实现")
        print("- 支持分页获取知识库列表")
        print("- 支持按知识库ID进行文档检索")
        print("- 支持配置检索参数和重排模型")
        return True
        
    except Exception as e:
        print(f"\n❌ 测试失败: {str(e)}")
        print("\n请检查:")
        print("1. Dify API URL是否正确（如: https://api.dify.ai）")
        print("2. API Key是否有效且具有知识库访问权限")
        print("3. 网络连接是否正常")
        print("4. Dify服务是否可访问")
        print("5. 知识库是否已创建并完成索引")
        return False

if __name__ == "__main__":
    success = test_dify_integration()
    sys.exit(0 if success else 1)