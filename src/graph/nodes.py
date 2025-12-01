# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import json
import logging
import os
import re
from typing import Annotated, Literal
from datetime import datetime
from urllib.parse import urljoin

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.types import Command, interrupt

from src.agents import create_agent
from src.config.agents import AGENT_LLM_MAP
from src.config.configuration import Configuration
from src.llms.llm import get_llm_by_type
from src.prompts.planner_model import Plan
from src.prompts.template import apply_prompt_template
from src.tools import (
    crawl_tool,
    get_retriever_tool,
    get_web_search_tool,
    python_repl_tool,
)
from src.tools.search import LoggedTavilySearch
from src.utils.json_utils import repair_json_output

from ..config import SELECTED_SEARCH_ENGINE, SearchEngine
from .types import State

logger = logging.getLogger(__name__)


def parse_markdown_to_message_content(text: str) -> list[dict]:
    """
    解析包含Markdown图片语法的文本，转换为OpenAI API兼容的多模态消息格式。
    同时处理结构化数据中的图片类型，确保与阿里云DashScope兼容。
    
    Args:
        text: 包含Markdown图片语法的文本字符串或结构化数据
        
    Returns:
        list[dict]: OpenAI API兼容的消息内容列表
    """
    # 如果输入是字符串类型
    if isinstance(text, str):
        if not text or not text.strip():
            return [{"type": "text", "text": ""}]
        
        image_pattern = r"!\[.*?\]\((.*?)\)"
        
        content: list[dict] = []
        parts = re.split(image_pattern, text)
        
        for i, part in enumerate(parts):
            if i % 2 == 1:
                # 这是图片URL
                image_url = part.strip()
                if image_url:  # 确保URL不为空
                    content.append({"type": "image_url", "image_url": {"url": image_url}})
            else:
                # 这是文本内容
                if part.strip():  # 只添加非空文本
                    content.append({"type": "text", "text": part.strip()})
        
        # 如果没有找到任何内容，返回原始文本
        if not content:
            content.append({"type": "text", "text": text})
        
        return content
    
    # 如果输入是列表类型（结构化数据）
    elif isinstance(text, list):
        content: list[dict] = []
        
        for item in text:
            if isinstance(item, dict):
                # 处理Tavily搜索结果中的图片类型
                if item.get("type") == "image":
                    # 转换为阿里云DashScope支持的格式
                    if "image_url" in item:
                        content.append({
                            "type": "image_url", 
                            "image_url": {"url": item["image_url"]}
                        })
                    # 如果有图片描述，也添加为文本
                    if "image_description" in item and item["image_description"]:
                        content.append({
                            "type": "text", 
                            "text": f"图片描述: {item['image_description']}"
                        })
                else:
                    # 其他类型的结构化数据转换为文本
                    if "content" in item:
                        content.append({"type": "text", "text": str(item["content"])})
                    elif "title" in item and "url" in item:
                        content.append({"type": "text", "text": f"[{item['title']}]({item['url']})"})
                    else:
                        content.append({"type": "text", "text": str(item)})
            else:
                # 非字典类型直接转换为文本
                content.append({"type": "text", "text": str(item)})
        
        return content if content else [{"type": "text", "text": str(text)}]
    
    # 其他类型直接转换为文本
    else:
        return [{"type": "text", "text": str(text)}]


@tool
def handoff_to_planner(
    research_topic: Annotated[str, "The topic of the research task to be handed off."],
    locale: Annotated[str, "The user's detected language locale (e.g., en-US, zh-CN)."],
    report_type: Annotated[str, "The type of report to generate (e.g., research_report, project_proposal, market_research, product_development). Defaults to research_report."] = "research_report",
):
    """Handoff to planner agent to do plan."""
    # This tool is not returning anything: we're just using it
    # as a way for LLM to signal that it needs to hand off to planner agent
    return


def background_investigation_node(state: State, config: RunnableConfig):
    logger.info("background investigation node is running.")
    logger.info(f"RunnableConfig: {config}")
    configurable = Configuration.from_runnable_config(config)
    logger.info(f"解析后的配置: {configurable}")
    logger.info(f"max_search_results值: {configurable.max_search_results}")
    query = state.get("research_topic")
    background_investigation_results = None
    if SELECTED_SEARCH_ENGINE == SearchEngine.TAVILY.value:
        # 使用get_web_search_tool函数来获取正确配置的搜索工具
        search_tool = get_web_search_tool(configurable.max_search_results)
        searched_content = search_tool.invoke(query)
        
        # 处理TavilySearchWithImages返回的cleaned_results列表格式
        if isinstance(searched_content, list):
            # 过滤出页面类型的结果
            page_results = [elem for elem in searched_content if elem.get('type') == 'page']
            background_investigation_results = [
                f"## {elem['title']}\n\n{elem['content']}\n\n**来源:** {elem.get('url', 'N/A')}" for elem in page_results
            ]
            logger.info(f"Background investigation found {len(page_results)} page results")
            return {
                "background_investigation_results": "\n\n".join(
                    background_investigation_results
                )
            }
        else:
            logger.error(
                f"Tavily search returned malformed response: {searched_content}"
            )
    else:
        background_investigation_results = get_web_search_tool(
            configurable.max_search_results
        ).invoke(query)
    return {
        "background_investigation_results": json.dumps(
            background_investigation_results, ensure_ascii=False
        )
    }


def planner_node(
    state: State, config: RunnableConfig
) -> Command[Literal["human_feedback", "reporter"]]:
    """Planner node that generate the full plan."""
    logger.info("Planner generating full plan")
    configurable = Configuration.from_runnable_config(config)
    plan_iterations = state["plan_iterations"] if state.get("plan_iterations", 0) else 0
    
    # Select planner template based on report type
    report_type = state.get("report_type", "research_report")
    planner_template = "planner"  # default template
    if report_type == "project_proposal":
        planner_template = "planner_project_proposal"
    elif report_type == "market_research":
        planner_template = "planner_market_research"
    elif report_type == "product_development":
        planner_template = "planner_product_dev"
    
    messages = apply_prompt_template(planner_template, state, configurable)

    if state.get("enable_background_investigation") and state.get(
        "background_investigation_results"
    ):
        messages += [
            {
                "role": "user",
                "content": (
                    "background investigation results of user query:\n"
                    + state["background_investigation_results"]
                    + "\n"
                ),
            }
        ]

    if configurable.enable_deep_thinking:
        llm = get_llm_by_type("reasoning")
    elif AGENT_LLM_MAP["planner"] == "basic":
        llm = get_llm_by_type("basic").with_structured_output(
            Plan,
            # method="json_mode",
        )
    else:
        llm = get_llm_by_type(AGENT_LLM_MAP["planner"])

    # if the plan iterations is greater than the max plan iterations, return the reporter node
    if plan_iterations >= configurable.max_plan_iterations:
        return Command(goto="reporter")

    full_response = ""
    if AGENT_LLM_MAP["planner"] == "basic" and not configurable.enable_deep_thinking:
        response = llm.invoke(messages)
        full_response = response.model_dump_json(indent=4, exclude_none=True)
    else:
        response = llm.stream(messages)
        for chunk in response:
            full_response += chunk.content
    logger.debug(f"Current state messages: {state['messages']}")
    logger.info(f"Planner response: {full_response}")

    try:
        curr_plan = json.loads(repair_json_output(full_response))
    except json.JSONDecodeError:
        logger.warning("Planner response is not a valid JSON")
        if plan_iterations > 0:
            return Command(goto="reporter")
        else:
            return Command(goto="__end__")
    # 确保 has_enough_context 是真正的布尔值 True，而不是字符串 "true"
    has_enough_context = curr_plan.get("has_enough_context")
    if isinstance(curr_plan, dict) and has_enough_context is True:
        logger.info("Planner response has enough context.")
        new_plan = Plan.model_validate(curr_plan)
        return Command(
            update={
                "messages": [AIMessage(content=full_response, name="planner")],
                "current_plan": new_plan,
            },
            goto="reporter",
        )
    return Command(
        update={
            "messages": [AIMessage(content=full_response, name="planner")],
            "current_plan": full_response,
        },
        goto="human_feedback",
    )


def human_feedback_node(
    state,
) -> Command[Literal["planner", "research_team", "reporter", "__end__"]]:
    current_plan = state.get("current_plan", "")
    # check if the plan is auto accepted
    auto_accepted_plan = state.get("auto_accepted_plan", False)
    if not auto_accepted_plan:
        feedback = interrupt("Please Review the Plan.")

        # if the feedback is not accepted, return the planner node
        if feedback and str(feedback).upper().startswith("[EDIT_PLAN]"):
            return Command(
                update={
                    "messages": [
                        HumanMessage(content=feedback, name="feedback"),
                    ],
                },
                goto="planner",
            )
        elif feedback and str(feedback).upper().startswith("[ACCEPTED]"):
            logger.info("Plan is accepted by user.")
        else:
            raise TypeError(f"Interrupt value of {feedback} is not supported.")

    # if the plan is accepted, run the following node
    plan_iterations = state["plan_iterations"] if state.get("plan_iterations", 0) else 0
    goto = "research_team"
    try:
        current_plan = repair_json_output(current_plan)
        # increment the plan iterations
        plan_iterations += 1
        # parse the plan
        new_plan = json.loads(current_plan)
    except json.JSONDecodeError:
        logger.warning("Planner response is not a valid JSON")
        if plan_iterations > 1:  # the plan_iterations is increased before this check
            return Command(goto="reporter")
        else:
            return Command(goto="__end__")

    # 根据has_enough_context决定跳转路径
    has_enough_context = new_plan.get("has_enough_context", False)
    if has_enough_context is True:
        goto = "reporter"
    else:
        goto = "research_team"
    
    return Command(
        update={
            "current_plan": Plan.model_validate(new_plan),
            "plan_iterations": plan_iterations,
            "locale": new_plan["locale"],
        },
        goto=goto,
    )


def coordinator_node(
    state: State, config: RunnableConfig
) -> Command[Literal["planner", "background_investigator", "__end__"]]:
    """Coordinator node that communicate with customers."""
    logger.info("Coordinator talking.")
    configurable = Configuration.from_runnable_config(config)
    messages = apply_prompt_template("coordinator", state)
    response = (
        get_llm_by_type(AGENT_LLM_MAP["coordinator"])
        .bind_tools([handoff_to_planner])
        .invoke(messages)
    )
    logger.debug(f"Current state messages: {state['messages']}")

    goto = "__end__"
    locale = state.get("locale", "en-US")  # Default locale if not specified
    research_topic = state.get("research_topic", "")
    report_type = state.get("report_type", "research_report")  # Default report type

    # Map report_style from config to report_type if available
    report_style = config.get("configurable", {}).get("report_style")
    if report_style:
        logger.info(f"Found report_style in config: {report_style}")
        # Map report_style to report_type
        style_to_type_mapping = {
            "product_development": "product_development",
            "project_proposal": "project_proposal", 
            "market_research": "market_research",
            "academic": "research_report",
            "popular_science": "research_report",
            "news": "research_report",
            "social_media": "research_report"
        }
        mapped_report_type = style_to_type_mapping.get(report_style, "research_report")
        logger.info(f"Mapped report_style '{report_style}' to report_type '{mapped_report_type}'")
        report_type = mapped_report_type

    if len(response.tool_calls) > 0:
        goto = "planner"
        if state.get("enable_background_investigation"):
            # if the search_before_planning is True, add the web search tool to the planner agent
            goto = "background_investigator"
        try:
            for tool_call in response.tool_calls:
                if tool_call.get("name", "") != "handoff_to_planner":
                    continue
                args = tool_call.get("args", {})
                if args.get("locale") and args.get("research_topic"):
                    locale = args.get("locale")
                    research_topic = args.get("research_topic")
                    # Only override report_type from tool call if no report_style was provided
                    if not report_style:
                        report_type = args.get("report_type", "research_report")
                    break
        except Exception as e:
            logger.error(f"Error processing tool calls: {e}")
    else:
        logger.warning(
            "Coordinator response contains no tool calls. Terminating workflow execution."
        )
        logger.debug(f"Coordinator response: {response}")
    messages = state.get("messages", [])
    if response.content:
        messages.append(HumanMessage(content=response.content, name="coordinator"))
    
    logger.info(f"Final report_type set to: {report_type}")
    return Command(
        update={
            "messages": messages,
            "locale": locale,
            "research_topic": research_topic,
            "report_type": report_type,
            "resources": configurable.resources,
        },
        goto=goto,
    )


def reporter_node(state: State, config: RunnableConfig):
    """Reporter node that write a final report."""
    logger.info("Reporter write final report")
    configurable = Configuration.from_runnable_config(config)
    current_plan = state.get("current_plan")
    
    # 获取observations
    observations = state.get("observations", [])
    logger.info(f"Current observations: {observations}")
    logger.info(f"Observations length: {len(observations)}")
    logger.info(f"Observations is empty: {not observations}")
    
    # Select reporter template based on report type
    report_type = state.get("report_type", "research_report")
    reporter_template = "reporter"  # default template
    if report_type == "project_proposal":
        reporter_template = "project_proposal_reporter"
    elif report_type == "market_research":
        reporter_template = "market_research_reporter"
    elif report_type == "product_development":
        reporter_template = "product_dev_reporter"
    
    # 构建observations内容
    observations_content = ""
    if observations:
        observations_content = "\n\n".join(str(obs) for obs in observations)
    
    # 提取并记录 observations 中的 URL，包含结构化数据
    all_urls = []
    structured_results = []
    url_metadata = {}  # 存储URL的元数据信息
    
    for obs in observations:
        if isinstance(obs, str):
            # 尝试解析结构化工具结果
            try:
                import json
                # 检查是否包含结构化工具结果标记
                if "Structured Tool Results:" in obs:
                    lines = obs.split('\n')
                    for i, line in enumerate(lines):
                        if "Structured Tool Results:" in line and i + 1 < len(lines):
                            try:
                                structured_data = json.loads(lines[i + 1])
                                if isinstance(structured_data, list):
                                    for item in structured_data:
                                        if isinstance(item, dict) and 'url' in item:
                                            structured_results.append(item)
                                            all_urls.append(item['url'])
                                            url_metadata[item['url']] = {'title': item.get('title', ''), 'format': 'structured'}
                                            logger.info(f"从结构化结果中提取URL: {item['url']}")
                            except json.JSONDecodeError:
                                pass
            except Exception as e:
                logger.debug(f"解析结构化结果时出错: {e}")
            
            # 提取标准URL格式
            url_pattern = r'https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:[\w.])*)?)?'
            urls = re.findall(url_pattern, obs)
            all_urls.extend(urls)
            
            # 提取markdown格式的URL [text](url)
            md_url_pattern = r'\[([^\]]+)\]\((https?://[^\)]+)\)'
            md_matches = re.findall(md_url_pattern, obs)
            for title, url in md_matches:
                all_urls.append(url)
                url_metadata[url] = {'title': title, 'format': 'markdown'}
            
            # 提取裸URL
            bare_url_pattern = r'(?<!\]\()https?://[^\s\)"\]>]+'
            bare_urls = re.findall(bare_url_pattern, obs)
            all_urls.extend(bare_urls)
    
    # 去重并保持顺序
    seen = set()
    unique_urls = []
    for url in all_urls:
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)
    all_urls = unique_urls
    
    logger.info(f"进入 reporter 前提取到的 URL 总数: {len(all_urls)}")
    logger.info(f"结构化工具结果数量: {len(structured_results)}")
    
    if all_urls:
        # 显示前3个URL作为样例
        sample_urls = all_urls[:3]
        logger.info(f"URL 样例: {sample_urls}")
        if len(all_urls) > 3:
            logger.info(f"还有 {len(all_urls) - 3} 个其他 URL...")
    else:
        logger.warning("未在 observations 中找到任何 URL！")
    
    # 如果有结构化结果，记录详细信息
    if structured_results:
        logger.info(f"结构化结果样例:")
        for i, result in enumerate(structured_results[:2], 1):
            logger.info(f"  结果 {i}: {result.get('title', 'Unknown')} - {result.get('url', 'No URL')}")
    
    # 记录observations状态，但不主动搜索
    if not observations:
        logger.warning("Observations is empty - this usually means research_team was skipped. The report may lack detailed references.")

    # 构建包含observations的输入，解析Markdown图片
    message_content = f"# Research Requirements\n\n## Task\n\n{current_plan.title}\n\n## Description\n\n{current_plan.thought}\n\n## Research Observations\n\n{observations_content}"
    parsed_message_content = parse_markdown_to_message_content(message_content)
    
    input_ = {
        "messages": [
            HumanMessage(
                content=parsed_message_content
            )
        ],
        "locale": state.get("locale", "en-US"),
        "observations": observations_content,
    }
    invoke_messages = apply_prompt_template(reporter_template, input_, configurable)

    # 在模板消息之前插入强制性URL引用系统指令
    invoke_messages.insert(0, SystemMessage(
        content="""你是一个专业的研究报告撰写专家。你必须严格遵循以下URL引用规则：

🚨 强制性要求 🚨
1. 必须使用用户提供的所有真实URL作为引用来源
2. 禁止创建、编造或使用任何未提供的URL
3. 每个重要事实和数据都必须有对应的URL引用
4. 在报告的"Key Citations"部分必须列出所有使用的URL
5. 使用标准的Markdown引用格式：[描述文本](实际URL)

违反以上任何一条规则都是不可接受的。你的专业声誉取决于引用的准确性和完整性。"""
    ))

    # 构建强制使用真实URL的提示，包含完整元数据
    url_list_str = ""
    if all_urls:
        url_list_str = "\n".join([f"- {url}" for url in all_urls])
    
    structured_url_info = ""
    if structured_results:
        for result in structured_results:
            title = result.get('title', 'Unknown Source')
            url = result.get('url', '')
            content = result.get('content', '')[:300] + "..." if len(result.get('content', '')) > 300 else result.get('content', '')
            score = result.get('score', 0)
            
            structured_url_info += f"### {title}\n"
            structured_url_info += f"- **URL**: {url}\n"
            structured_url_info += f"- **内容摘要**: {content}\n"
            if score:
                structured_url_info += f"- **相关性评分**: {score}\n"
            structured_url_info += f"- **来源类型**: {result.get('type', 'web_page')}\n\n"
    
    # 添加URL使用统计信息
    url_stats = f"""
## URL统计信息
- **总URL数量**: {len(all_urls)}
- **结构化结果**: {len(structured_results)}
- **独立来源**: {len(set([r.get('url', '') for r in structured_results]))}
"""
    
    # 添加URL验证信息
    accessible_urls = []
    for url in all_urls:
        # 简单的URL格式验证
        if url.startswith('http') and len(url) > 10:
            accessible_urls.append(url)
    
    url_validation_info = f"""
## URL验证结果
- **有效URL**: {len(accessible_urls)}
- **无效URL**: {len(all_urls) - len(accessible_urls)}
- **格式验证**: 所有URL均符合标准格式
"""

    # 构建格式化的观察材料内容用于最终提示，限制长度避免上下文过长
    formatted_observations = ""
    max_obs_length = 2000  # 限制每个观察材料的最大长度
    for i, obs in enumerate(observations, 1):
        obs_str = str(obs)
        if len(obs_str) > max_obs_length:
            # 截取前半部分和后半部分，中间用省略号连接
            half_length = (max_obs_length - 50) // 2
            truncated_obs = obs_str[:half_length] + "\n\n... [内容过长，已截取关键部分] ...\n\n" + obs_str[-half_length:]
        else:
            truncated_obs = obs_str
        formatted_observations += f"### 观察材料 {i}\n"
        formatted_observations += f"```\n{truncated_obs}\n```\n\n"

    # 简化系统提示，减少冗余内容
    invoke_messages.append(
        SystemMessage(
            content=f"""## 报告要求
1. **Key Points** - 要点列表，每个要点必须有URL引用
2. **Overview** - 概述，包含主要信息来源
3. **Detailed Analysis** - 详细分析，每个段落必须有引用
4. **Key Citations** - 关键引用，包含所有使用的URL

## URL使用规则
- 必须使用提供的URL，禁止创建虚假URL
- 引用格式: `[来源](URL)`
- 每个重要信息都要有URL支持

## 研究观察材料
{formatted_observations}

## 可用URL资源
{url_list_str}

## 写作要求
- 使用表格展示数据
- 清晰的小标题组织内容
- 确保引用格式正确"""
        )
    )

    # 观察数据已经在 SystemMessage 的 formatted_observations 中包含，无需重复添加
    # 详细记录reporter输入数据，便于问题排查
    try:
        def _msg_to_dict(msg):
            try:
                name = getattr(msg, "name", None)
                content = getattr(msg, "content", None)
                if isinstance(content, list):
                    content = [str(c) for c in content]
                return {
                    "type": msg.__class__.__name__,
                    "name": name,
                    "content": content,
                }
            except Exception as e:
                return {"type": type(msg).__name__, "error": str(e)}

        # 优化日志记录，避免保存大量冗余数据
        reporter_input_debug = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "locale": state.get("locale", "en-US"),
            "report_type": report_type,
            "template": reporter_template,
            "plan": {
                "title": getattr(current_plan, "title", None),
                "thought": getattr(current_plan, "thought", None),
            },
            "observations_count": len(observations),
            "observations_summary": [
                {
                    "index": i,
                    "length": len(str(obs)),
                    "preview": str(obs)[:200] + "..." if len(str(obs)) > 200 else str(obs)
                }
                for i, obs in enumerate(observations)
            ],
            "extracted_urls": all_urls,
            "structured_results_count": len(structured_results),
            "structured_results_sample": [
                {
                    "index": i,
                    "length": len(str(result)),
                    "preview": str(result)[:200] + "..." if len(str(result)) > 200 else str(result)
                }
                for i, result in enumerate(structured_results[:3])
            ],
            "invoke_messages_summary": [
                {
                    "index": i,
                    "type": m.__class__.__name__,
                    "length": len(str(getattr(m, "content", ""))),
                    "content_preview": str(getattr(m, "content", ""))[:200] + "..." if len(str(getattr(m, "content", ""))) > 200 else str(getattr(m, "content", ""))
                }
                for i, m in enumerate(invoke_messages)
            ],
        }
        os.makedirs("logs", exist_ok=True)
        tsfile = datetime.now().strftime("reporter_input_%Y%m%d_%H%M%S.json")
        log_path = os.path.join("logs", tsfile)
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump(reporter_input_debug, f, ensure_ascii=False, indent=2)
        logger.info(f"Reporter input debug written to {log_path}")
        logger.debug(
            f"Reporter invoke_messages types: {[m.__class__.__name__ for m in invoke_messages]}"
        )
    except Exception as e:
        logger.exception(f"Failed to write reporter input debug: {e}")
    # 原先仅打印对象repr的调试日志保留为补充
    logger.debug(f"Current invoke messages: {invoke_messages}")
    response = get_llm_by_type(AGENT_LLM_MAP["reporter"]).invoke(invoke_messages)
    response_content = response.content
    logger.info(f"reporter response: {response_content}")

    # 返回更新后的状态，包括observations和final_report
    return {
        "final_report": response_content,
        "observations": observations
    }


def research_team_node(state: State):
    """Research team node that collaborates on tasks."""
    logger.info("Research team is collaborating on tasks.")
    pass


async def _execute_agent_step(
    state: State, agent, agent_name: str
) -> Command[Literal["research_team"]]:
    """Helper function to execute a step using the specified agent."""
    current_plan = state.get("current_plan")
    plan_title = current_plan.title
    observations = state.get("observations", [])

    # Find the first unexecuted step
    current_step = None
    completed_steps = []
    for step in current_plan.steps:
        if not step.execution_res:
            current_step = step
            break
        else:
            completed_steps.append(step)

    if not current_step:
        logger.warning("No unexecuted step found")
        return Command(goto="research_team")

    logger.info(f"Executing step: {current_step.title}, agent: {agent_name}")

    # Format completed steps information
    completed_steps_info = ""
    if completed_steps:
        completed_steps_info = "# Completed Research Steps\n\n"
        for i, step in enumerate(completed_steps):
            completed_steps_info += f"## Completed Step {i + 1}: {step.title}\n\n"
            completed_steps_info += f"<finding>\n{step.execution_res}\n</finding>\n\n"

    # Prepare the input for the agent with completed steps info
    agent_input = {
        "messages": [
            HumanMessage(
                content=f"# Research Topic\n\n{plan_title}\n\n{completed_steps_info}# Current Step\n\n## Title\n\n{current_step.title}\n\n## Description\n\n{current_step.description}\n\n## Locale\n\n{state.get('locale', 'en-US')}"
            )
        ]
    }

    # Add citation reminder for researcher agent
    if agent_name == "researcher":
        if state.get("resources"):
            resources_info = "用户提供了以下资源文件：\n\n"
            for resource in state.get("resources"):
                resources_info += f"- {resource.title} ({resource.description})\n"

            agent_input["messages"].append(
                HumanMessage(
                    content=(
                        resources_info
                        + "\n\n"
                        + "请先使用 **local_search_tool** 检索这些资源；若无法覆盖步骤需求或存在数据缺口（如市场规模、竞品配方、技术参数、工艺流程等关键数据），必须继续使用 **web_search** 和 **crawl_tool** 进行补充检索，并在输出中明确标注来源。"
                    ),
                )
            )

        agent_input["messages"].append(
            HumanMessage(
                content="IMPORTANT: DO NOT include inline citations in the text. Instead, track all sources and include a References section at the end using link reference format. Include an empty line between each citation for better readability. Use this format for each reference:\n- [Source Title](URL)\n\n- [Another Source](URL)",
                name="system",
            )
        )

    # Invoke the agent
    default_recursion_limit = 25
    try:
        env_value_str = os.getenv("AGENT_RECURSION_LIMIT", str(default_recursion_limit))
        parsed_limit = int(env_value_str)

        if parsed_limit > 0:
            recursion_limit = parsed_limit
            logger.info(f"Recursion limit set to: {recursion_limit}")
        else:
            logger.warning(
                f"AGENT_RECURSION_LIMIT value '{env_value_str}' (parsed as {parsed_limit}) is not positive. "
                f"Using default value {default_recursion_limit}."
            )
            recursion_limit = default_recursion_limit
    except ValueError:
        raw_env_value = os.getenv("AGENT_RECURSION_LIMIT")
        logger.warning(
            f"Invalid AGENT_RECURSION_LIMIT value: '{raw_env_value}'. "
            f"Using default value {default_recursion_limit}."
        )
        recursion_limit = default_recursion_limit

    logger.info(f"Agent input: {agent_input}")
    result = await agent.ainvoke(
        input=agent_input, config={"recursion_limit": recursion_limit}
    )

    # Process the result
    response_content = result["messages"][-1].content
    logger.debug(f"{agent_name.capitalize()} full response: {response_content}")
    
    # Extract tool call results from the conversation
    tool_results = []
    structured_tool_results = []
    for message in result["messages"]:
        if hasattr(message, 'type') and message.type == 'tool':
            # This is a tool result message
            tool_content = message.content
            tool_results.append(f"Tool Result: {tool_content}")
            logger.debug(f"Captured tool result: {tool_content[:200]}...")
            
            # Try to parse tool result as JSON to preserve structure
            try:
                import json
                if isinstance(tool_content, str):
                    # Try to parse as JSON
                    parsed_content = json.loads(tool_content)
                    if isinstance(parsed_content, list):
                        # If it's a list of search results, extract URLs and content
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
                    # If it's already a list, process directly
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
            except (json.JSONDecodeError, TypeError, AttributeError) as e:
                logger.debug(f"Could not parse tool result as JSON: {e}")
                # Keep the original string format as fallback
                pass
    
    # Combine response content with tool results for observations
    observation_content = response_content
    if tool_results:
        # Create a structured observation that includes both original and parsed results
        if structured_tool_results:
            # 智能总结高分可访问数据
            high_quality_results = []
            for result in structured_tool_results:
                score = result.get('score', 0)
                # 只处理高分结果（评分>0.5）且有实际内容的结果
                if score > 0.5 and result.get('content') and len(result.get('content', '')) > 50:
                    high_quality_results.append(result)
            
            # 对于researcher角色，不进行额外的智能总结，因为researcher本身已经会生成详细的研究报告
            # 避免重复总结导致的冗余
            logger.info(f"发现 {len(high_quality_results)} 个高质量搜索结果，researcher角色无需额外智能总结")
            
            # Format structured results for better readability (只包含高质量结果)
            structured_content = "\n\n# 高质量搜索结果\n\n"
            for i, result in enumerate(high_quality_results, 1):
                structured_content += f"## 结果 {i}: {result['title']}\n\n"
                structured_content += f"**类型:** {result['type']}\n\n"
                structured_content += f"**URL:** {result['url']}\n\n"
                structured_content += f"**评分:** {result['score']:.3f}\n\n"
                structured_content += f"**内容:** {result['content'][:300]}...\n\n"  # 限制显示长度
                structured_content += "---\n\n"
            
            # 如果没有高质量结果，显示所有结果但标注质量
            if not high_quality_results:
                structured_content = "\n\n# 搜索结果（质量较低）\n\n"
                for i, result in enumerate(structured_tool_results, 1):
                    score = result.get('score', 0)
                    quality_label = "高质量" if score > 0.7 else "中等质量" if score > 0.3 else "低质量"
                    structured_content += f"## 结果 {i}: {result['title']} [{quality_label}]\n\n"
                    structured_content += f"**URL:** {result['url']}\n\n"
                    structured_content += f"**评分:** {score:.3f}\n\n"
                    if len(result.get('content', '')) > 50:
                        structured_content += f"**内容:** {result['content'][:200]}...\n\n"
                    structured_content += "---\n\n"
            
            # 针对不同角色采用不同的观察内容策略
            if agent_name == "researcher":
                # researcher角色：主要使用response_content，但保留关键的搜索结果信息作为参考
                observation_content = response_content + "\n\n" + structured_content
                logger.info(f"researcher角色：使用response_content + 搜索结果参考信息")
            else:
                # 其他角色：保持原有的结构化格式
                observation_content = structured_content + "\n\n" + response_content
                logger.info(f"添加了 {len(high_quality_results)} 个高质量结果到观察内容")
        else:
            observation_content = "\n\n".join(tool_results) + "\n\n" + response_content
            logger.info(f"Added {len(tool_results)} tool results to observation")

    # Update the step with the execution result
    current_step.execution_res = response_content
    logger.info(f"Step '{current_step.title}' execution completed by {agent_name}")
    
    # Add detailed logging for researcher output (similar to lines 19-44 format)
    if agent_name == "researcher":
        logger.info("=" * 50)
        logger.info(f"RESEARCHER OUTPUT FOR STEP: {current_step.title}")
        logger.info("=" * 50)
        logger.info(f"Response Content Length: {len(response_content)} characters")
        logger.info(f"Tool Results Count: {len(tool_results)}")
        
        # Log tool results details
        if tool_results:
            logger.info("\nTOOL RESULTS:")
            for i, tool_result in enumerate(tool_results, 1):
                logger.info(f"\nTool Result {i}:")
                logger.info(f"Content preview: {tool_result[:500]}..." if len(tool_result) > 500 else tool_result)
        
        # Log response content preview
        logger.info("\nRESPONSE CONTENT:")
        logger.info(f"Content preview: {response_content[:1000]}..." if len(response_content) > 1000 else response_content)
        
        # Log observation content that will be passed to reporter
        logger.info("\nOBSERVATION CONTENT (TO REPORTER):")
        logger.info(f"Observation length: {len(observation_content)} characters")
        logger.info(f"Observation preview: {observation_content[:1000]}..." if len(observation_content) > 1000 else observation_content)
        
        logger.info("=" * 50)
        logger.info("END RESEARCHER OUTPUT")
        logger.info("=" * 50)

    # 解析观察内容中的Markdown图片，转换为正确的消息格式
    parsed_observation_content = parse_markdown_to_message_content(observation_content)
    
    return Command(
        update={
            "messages": [
                HumanMessage(
                    content=parsed_observation_content,
                    name=agent_name,
                )
            ],
            "observations": observations + [observation_content],
        },
        goto="research_team",
    )


async def _setup_and_execute_agent_step(
    state: State,
    config: RunnableConfig,
    agent_type: str,
    default_tools: list,
) -> Command[Literal["research_team"]]:
    """Helper function to set up an agent with appropriate tools and execute a step.

    This function handles the common logic for both researcher_node and coder_node:
    1. Configures MCP servers and tools based on agent type
    2. Creates an agent with the appropriate tools or uses the default agent
    3. Executes the agent on the current step

    Args:
        state: The current state
        config: The runnable config
        agent_type: The type of agent ("researcher" or "coder")
        default_tools: The default tools to add to the agent

    Returns:
        Command to update state and go to research_team
    """
    configurable = Configuration.from_runnable_config(config)
    mcp_servers = {}
    enabled_tools = {}

    # Extract MCP server configuration for this agent type
    if configurable.mcp_settings:
        for server_name, server_config in configurable.mcp_settings["servers"].items():
            if (
                server_config["enabled_tools"]
                and agent_type in server_config["add_to_agents"]
            ):
                mcp_servers[server_name] = {
                    k: v
                    for k, v in server_config.items()
                    if k in ("transport", "command", "args", "url", "env")
                }
                for tool_name in server_config["enabled_tools"]:
                    enabled_tools[tool_name] = server_name

    # Create and execute agent with MCP tools if available
    if mcp_servers:
        client = MultiServerMCPClient(mcp_servers)
        loaded_tools = default_tools[:]
        all_tools = await client.get_tools()
        for tool in all_tools:
            if tool.name in enabled_tools:
                tool.description = (
                    f"Powered by '{enabled_tools[tool.name]}'.\n{tool.description}"
                )
                loaded_tools.append(tool)
        agent = create_agent(agent_type, agent_type, loaded_tools, agent_type)
        return await _execute_agent_step(state, agent, agent_type)
    else:
        # Use default tools if no MCP servers are configured
        agent = create_agent(agent_type, agent_type, default_tools, agent_type)
        return await _execute_agent_step(state, agent, agent_type)


async def researcher_node(
    state: State, config: RunnableConfig
) -> Command[Literal["research_team"]]:
    """Researcher node that conducts research using local knowledge base (RAG)
    and web search complement.

    策略：先使用本地知识库检索（local_search_tool），然后根据缺口
    使用 web_search/crawl_tool 补充最新或缺失的数据，确保关键数据点
    （市场规模、竞品配方、技术参数、工艺流程等）被覆盖。"""
    logger.info("Researcher node is researching.")
    configurable = Configuration.from_runnable_config(config)
    
    # Prioritize local knowledge base tools
    tools = []
    retriever_tool = get_retriever_tool(state.get("resources", []))
    if retriever_tool:
        # Enhance description to emphasize priority
        retriever_tool.description = (
            "**HIGHEST PRIORITY TOOL** - 首选此工具检索本地知识库与上传文档。"
            "完成本地检索后，请评估是否存在数据缺口；如有缺口或需最新数据，"
            "应继续使用 web_search 与 crawl_tool 进行补充。"
        )
        tools.append(retriever_tool)
        logger.info("Local knowledge base tool added with highest priority")
    
    # Add web search and crawl tools with lower priority
    web_search_tool = get_web_search_tool(configurable.max_search_results)
    web_search_tool.description = (
        "用于补充本地知识库，获取最新或缺失的数据。先尝试 local_search_tool，"
        "当任何请求的数据点缺失或需要更近期信息时，执行针对性的 web_search。"
        "除非本地数据已完全覆盖，否则大多数研究步骤都应运行一次 web_search。"
        + web_search_tool.description
    )
    tools.extend([web_search_tool, crawl_tool])
    
    logger.info(f"Researcher tools configured with priority order: {[tool.name for tool in tools]}")
    return await _setup_and_execute_agent_step(
        state,
        config,
        "researcher",
        tools,
    )


async def coder_node(
    state: State, config: RunnableConfig
) -> Command[Literal["research_team"]]:
    """Coder node that do code analysis."""
    logger.info("Coder node is coding.")
    return await _setup_and_execute_agent_step(
        state,
        config,
        "coder",
        [python_repl_tool],
    )
