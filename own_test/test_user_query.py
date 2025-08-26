#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试用户实际查询在Dify知识库中的检索结果
"""

import os
import sys
sys.path.append('/home/admin1/work/deer-flow')

from src.rag.dify import DifyProvider

def test_user_query():
    """测试用户实际查询的检索结果"""
    print("\n=== 测试用户查询在Dify知识库中的检索结果 ===")
    
    # 初始化Dify提供商
    dify = DifyProvider()
    
    # 用户的实际查询
    user_query = "双优蛋白粉片配方工艺开发及质量标准研究立项报告"
    print(f"用户查询: {user_query}")
    
    try:
        # 获取知识库列表
        print("\n1. 获取知识库列表...")
        resources = dify.list_resources()
        print(f"   找到 {len(resources)} 个知识库")
        
        for i, resource in enumerate(resources[:5], 1):
            print(f"   {i}. {resource.title} (URI: {resource.uri})")
            if hasattr(resource, 'description') and resource.description:
                print(f"      描述: {resource.description}")
        
        if len(resources) > 5:
            print(f"   ... 还有 {len(resources) - 5} 个知识库")
        
        # 在每个知识库中搜索用户查询
        print(f"\n2. 在各知识库中搜索用户查询...")
        for resource in resources:
            print(f"\n   搜索知识库: {resource.title}")
            print(f"   知识库URI: {resource.uri}")
            
            try:
                # 查询相关文档
                results = dify.query_relevant_documents(
                    query=user_query,
                    resources=[resource]  # 传递Resource对象列表
                )
                
                if results:
                    print(f"   ✅ 检索到 {len(results)} 个相关文档")
                    for j, doc in enumerate(results, 1):
                        print(f"      {j}. {getattr(doc, 'title', 'N/A')} (ID: {doc.id})")
                        # 获取文档内容
                        if hasattr(doc, 'chunks') and doc.chunks:
                            content_preview = doc.chunks[0].content[:100].replace('\n', ' ')
                        else:
                            content_preview = 'N/A'
                        print(f"         内容预览: {content_preview}...")
                        if hasattr(doc, 'chunks') and doc.chunks:
                            print(f"         相似度分数: {doc.chunks[0].similarity}")
                        print(f"         URL: {getattr(doc, 'url', 'N/A')}")
                else:
                    print("   ❌ 未找到相关文档")
                    
            except Exception as e:
                print(f"   ❌ 搜索失败: {str(e)}")
        
        # 测试一些可能相关的关键词
        print(f"\n3. 测试相关关键词搜索...")
        keywords = ["蛋白粉", "配方工艺", "质量标准", "立项报告", "产品开发"]
        
        for keyword in keywords:
            print(f"\n   关键词: {keyword}")
            # 在第一个知识库中搜索
            if resources:
                try:
                    results = dify.query_relevant_documents(
                        query=keyword,
                        resources=[resources[0]]  # 传递Resource对象列表
                    )
                    
                    if results:
                        print(f"   ✅ 检索到 {len(results)} 个相关文档")
                        for doc in results:
                            if hasattr(doc, 'chunks') and doc.chunks:
                                content_preview = doc.chunks[0].content[:80].replace('\n', ' ')
                                similarity = doc.chunks[0].similarity
                            else:
                                content_preview = 'N/A'
                                similarity = 'N/A'
                            print(f"      - {content_preview}... (分数: {similarity})")
                    else:
                        print("   ❌ 未找到相关文档")
                        
                except Exception as e:
                    print(f"   ❌ 搜索失败: {str(e)}")
        
    except Exception as e:
        print(f"❌ 测试失败: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_user_query()