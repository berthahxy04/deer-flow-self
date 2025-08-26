#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Word文档解析器
用于解析Word文档内容并生成提示词模板
"""

import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple
import docx
from docx.document import Document
from docx.text.paragraph import Paragraph
from docx.table import Table


class WordDocumentParser:
    """Word文档解析器类"""
    
    def __init__(self, doc_path: str):
        """
        初始化解析器
        
        Args:
            doc_path: Word文档路径
        """
        self.doc_path = doc_path
        self.document = None
        self.content_structure = {
            'title': '',
            'sections': [],
            'tables': [],
            'metadata': {}
        }
    
    def load_document(self) -> bool:
        """
        加载Word文档
        
        Returns:
            bool: 加载是否成功
        """
        try:
            self.document = docx.Document(self.doc_path)
            return True
        except Exception as e:
            print(f"加载文档失败: {e}")
            return False
    
    def extract_title(self) -> str:
        """
        提取文档标题
        
        Returns:
            str: 文档标题
        """
        if not self.document:
            return ""
        
        # 尝试从第一个段落获取标题
        for paragraph in self.document.paragraphs:
            if paragraph.text.strip():
                # 检查是否为标题样式
                if paragraph.style.name.startswith('Heading') or '标题' in paragraph.style.name:
                    return paragraph.text.strip()
                # 如果第一个非空段落包含"报告"等关键词，认为是标题
                if any(keyword in paragraph.text for keyword in ['报告', '立项', '调研', '研究']):
                    return paragraph.text.strip()
        
        return ""
    
    def extract_sections(self) -> List[Dict]:
        """
        提取文档章节结构
        
        Returns:
            List[Dict]: 章节列表
        """
        if not self.document:
            return []
        
        sections = []
        current_section = None
        
        for paragraph in self.document.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue
            
            # 检查是否为章节标题
            if self._is_section_header(paragraph, text):
                if current_section:
                    sections.append(current_section)
                
                current_section = {
                    'title': text,
                    'content': [],
                    'level': self._get_heading_level(paragraph)
                }
            elif current_section:
                current_section['content'].append(text)
            else:
                # 如果还没有章节，创建一个默认章节
                if not sections:
                    current_section = {
                        'title': '前言',
                        'content': [text],
                        'level': 1
                    }
        
        if current_section:
            sections.append(current_section)
        
        return sections
    
    def extract_tables(self) -> List[Dict]:
        """
        提取文档中的表格
        
        Returns:
            List[Dict]: 表格列表
        """
        if not self.document:
            return []
        
        tables = []
        for i, table in enumerate(self.document.tables):
            table_data = {
                'index': i,
                'headers': [],
                'rows': []
            }
            
            # 提取表头
            if table.rows:
                header_row = table.rows[0]
                table_data['headers'] = [cell.text.strip() for cell in header_row.cells]
                
                # 提取数据行
                for row in table.rows[1:]:
                    row_data = [cell.text.strip() for cell in row.cells]
                    table_data['rows'].append(row_data)
            
            tables.append(table_data)
        
        return tables
    
    def _is_section_header(self, paragraph: Paragraph, text: str) -> bool:
        """
        判断段落是否为章节标题
        
        Args:
            paragraph: 段落对象
            text: 段落文本
        
        Returns:
            bool: 是否为章节标题
        """
        # 检查样式
        if paragraph.style.name.startswith('Heading') or '标题' in paragraph.style.name:
            return True
        
        # 检查格式（粗体、居中等）
        if paragraph.runs:
            first_run = paragraph.runs[0]
            if first_run.bold:
                return True
        
        # 检查文本模式
        section_patterns = [
            r'^[一二三四五六七八九十]+[、．]',  # 中文数字编号
            r'^\d+[、．]',  # 阿拉伯数字编号
            r'^[（(]\d+[）)]',  # 括号数字
            r'^第[一二三四五六七八九十]+[章节部分]',  # 第X章
        ]
        
        import re
        for pattern in section_patterns:
            if re.match(pattern, text):
                return True
        
        return False
    
    def _get_heading_level(self, paragraph: Paragraph) -> int:
        """
        获取标题级别
        
        Args:
            paragraph: 段落对象
        
        Returns:
            int: 标题级别
        """
        style_name = paragraph.style.name
        if 'Heading' in style_name:
            try:
                return int(style_name.replace('Heading ', ''))
            except:
                return 1
        return 1
    
    def parse(self) -> Dict:
        """
        解析文档
        
        Returns:
            Dict: 解析结果
        """
        if not self.load_document():
            return self.content_structure
        
        self.content_structure['title'] = self.extract_title()
        self.content_structure['sections'] = self.extract_sections()
        self.content_structure['tables'] = self.extract_tables()
        
        # 提取元数据
        self.content_structure['metadata'] = {
            'file_name': os.path.basename(self.doc_path),
            'total_paragraphs': len(self.document.paragraphs),
            'total_tables': len(self.document.tables)
        }
        
        return self.content_structure


def parse_word_documents(docs_dir: str) -> Dict[str, Dict]:
    """
    解析指定目录下的所有Word文档
    
    Args:
        docs_dir: 文档目录路径
    
    Returns:
        Dict[str, Dict]: 文档名到解析结果的映射
    """
    results = {}
    docs_path = Path(docs_dir)
    
    if not docs_path.exists():
        print(f"目录不存在: {docs_dir}")
        return results
    
    # 查找所有Word文档
    word_files = list(docs_path.glob('*.docx')) + list(docs_path.glob('*.doc'))
    
    for doc_file in word_files:
        print(f"正在解析: {doc_file.name}")
        parser = WordDocumentParser(str(doc_file))
        results[doc_file.stem] = parser.parse()
    
    return results


def main():
    """
    主函数
    """
    # 设置文档目录
    docs_dir = "/home/admin1/work/deer-flow/src/prompts/docs"
    
    # 解析所有文档
    results = parse_word_documents(docs_dir)
    
    # 输出解析结果
    for doc_name, content in results.items():
        print(f"\n=== {doc_name} ===")
        print(f"标题: {content['title']}")
        print(f"章节数: {len(content['sections'])}")
        print(f"表格数: {len(content['tables'])}")
        
        print("\n章节结构:")
        for i, section in enumerate(content['sections'], 1):
            print(f"  {i}. {section['title']} (级别: {section['level']})")
            if section['content']:
                print(f"     内容预览: {section['content'][0][:50]}...")
    
    return results


if __name__ == "__main__":
    main()