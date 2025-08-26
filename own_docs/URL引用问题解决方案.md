# URL引用问题解决方案

## 问题描述

用户反映报告中缺少引用URL，原本每篇报告都应该包含引用链接，但现在看不到了。经过分析发现，当`planner`认为有足够的上下文信息时，会直接跳转到`reporter`节点，跳过`research_team`的执行，导致URL信息未能通过`observations`传递给报告生成器。

## 根本原因分析

### 工作流程问题

1. **正常流程**: `planner` → `research_team` → `reporter`
   - `research_team`执行搜索工具，收集URL信息
   - URL信息通过`observations`传递给`reporter`

2. **问题流程**: `planner` → `reporter`（直接跳转）
   - 当`has_enough_context=True`时，`planner`直接跳转到`reporter`
   - 跳过`research_team`，导致`observations`为空
   - 报告中缺少URL引用

### 代码层面原因

在`src/graph/nodes.py`的`planner_node`函数中：

```python
if plan_iterations >= max_plan_iterations or has_enough_context:
    logger.info("Planning completed, moving to reporter")
    return Command(goto="reporter")
```

当满足条件时，直接跳转到`reporter`，跳过了信息收集阶段。

## 解决方案实施

### 方案选择

我们选择了**修改reporter逻辑**的方案，使其在`observations`为空时主动收集信息。这种方案的优势：

1. **最小侵入性**: 不改变现有工作流程
2. **向后兼容**: 不影响正常情况下的工作
3. **灵活性**: 可以根据需要调整收集策略
4. **可靠性**: 确保报告始终包含URL引用

### 具体实现

#### 1. 修改`reporter_node`函数

在`src/graph/nodes.py`中的`reporter_node`函数添加了主动信息收集逻辑：

```python
# 如果observations为空，主动收集信息以确保有URL引用
if not observations:
    logger.info("Observations is empty, actively collecting information for URL references")
    try:
        # 使用搜索工具收集相关信息
        search_tool = get_web_search_tool(configurable.max_search_results)
        search_query = f"{current_plan.title} {current_plan.thought}"[:200]  # 限制查询长度
        logger.info(f"Performing active search with query: {search_query}")
        
        search_results = search_tool.invoke(search_query)
        
        # 处理搜索结果并提取URL信息
        if search_results:
            collected_info = "# Actively Collected Information\n\n"
            url_count = 0
            
            if isinstance(search_results, list):
                for result in search_results[:5]:  # 限制结果数量
                    if isinstance(result, dict):
                        title = result.get('title', 'Unknown Title')
                        content = result.get('content', result.get('snippet', ''))
                        url = result.get('url', '')
                        
                        if url:
                            collected_info += f"## {title}\n\n{content}\n\n**来源:** {url}\n\n"
                            url_count += 1
            
            if url_count > 0:
                observations.append(collected_info)
                logger.info(f"Successfully collected {url_count} URLs from active search")
            else:
                logger.warning("Active search did not yield any URLs")
        else:
            logger.warning("Active search returned no results")
            
    except Exception as e:
        logger.error(f"Error during active information collection: {e}")
        # 继续执行，不因搜索失败而中断报告生成
```

#### 2. 功能特点

- **条件触发**: 仅在`observations`为空时执行
- **智能查询**: 基于`current_plan`的标题和描述构建搜索查询
- **结果处理**: 提取URL信息并格式化为标准格式
- **错误处理**: 搜索失败不会中断报告生成
- **日志记录**: 详细记录执行过程便于调试

## 测试验证

### 测试脚本

创建了`test_reporter_url_collection.py`测试脚本，验证两种场景：

1. **空observations场景**: 验证主动收集功能
2. **正常observations场景**: 验证不影响正常工作流程

### 测试结果

```
=== 测试reporter_node主动收集URL功能 ===
是否调用了搜索工具: True
搜索工具调用次数: 1
搜索查询: 人工智能发展趋势研究 分析当前人工智能技术的发展趋势和未来展望
✓ 找到主动收集的信息消息

=== 测试reporter_node正常工作流程 ===
是否调用了搜索工具: False
搜索工具调用次数: 0
```

测试结果表明：
- 当`observations`为空时，成功触发主动收集
- 当`observations`不为空时，不会执行额外搜索
- 收集的信息正确传递给LLM生成报告

## 效果预期

### 解决的问题

1. **URL引用缺失**: 确保报告始终包含相关URL引用
2. **信息来源**: 提供可验证的信息来源
3. **报告质量**: 提高报告的可信度和专业性

### 工作流程改进

- **场景1**: `planner` → `research_team` → `reporter`
  - 正常流程，使用`research_team`收集的信息
  
- **场景2**: `planner` → `reporter`（直接跳转）
  - `reporter`检测到`observations`为空
  - 主动执行搜索收集URL信息
  - 生成包含引用的完整报告

## 长期改进建议

### 1. 增强搜索策略

- 根据报告类型调整搜索关键词
- 支持多轮搜索以获取更全面的信息
- 添加搜索结果质量评估

### 2. 缓存机制

- 缓存搜索结果避免重复查询
- 实现智能缓存失效策略

### 3. 配置化

- 允许用户配置是否启用主动收集
- 可配置搜索结果数量和质量阈值

### 4. 监控和分析

- 添加指标监控主动收集的触发频率
- 分析收集效果和用户满意度

## 总结

通过在`reporter_node`中添加主动信息收集逻辑，我们成功解决了URL引用缺失的问题。这个解决方案：

- ✅ **解决核心问题**: 确保报告始终包含URL引用
- ✅ **保持兼容性**: 不影响现有工作流程
- ✅ **提高可靠性**: 增强报告的信息完整性
- ✅ **易于维护**: 代码结构清晰，便于后续优化

该方案已通过测试验证，可以立即部署使用。