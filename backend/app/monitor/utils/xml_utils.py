from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Optional


DEFAULT_NS = "urn:psialliance-org"


def build_ns(root: ET.Element) -> dict[str, str]:
    """根据根节点自动识别返回XML的namespace。"""
    if root.tag.startswith("{") and "}" in root.tag:
        return {"hik": root.tag[1:].split("}", 1)[0]}
    return {"hik": DEFAULT_NS}


def get_text(element: Optional[ET.Element], path: str, ns: dict[str, str]) -> Optional[str]:
    """安全读取XML节点文本，处理namespace"""
    if element is None:
        return None
    try:
        node = element.find(path, ns)
        if node is not None and node.text:
            return node.text.strip()
        return None
    except Exception:
        return None


def parse_search_xml(xml_content: str) -> dict:
    """
    解析海康搜索返回的XML
    
    返回包含 numOfMatches 和 matchList 的字典
    """
    try:
        root = ET.fromstring(xml_content)
        ns = build_ns(root)

        num_of_matches = 0
        num_node = root.find(".//hik:numOfMatches", ns)
        if num_node is not None and num_node.text:
            try:
                num_of_matches = int(num_node.text.strip())
            except ValueError:
                pass

        items = []
        match_list = root.find(".//hik:matchList", ns)
        if match_list is not None:
            for idx, item in enumerate(match_list.findall("hik:searchMatchItem", ns), start=1):
                track_id = get_text(item, "hik:trackID", ns) or ""

                time_span = item.find("hik:timeSpan", ns)
                start_time = ""
                end_time = ""
                if time_span is not None:
                    start_time = get_text(time_span, "hik:startTime", ns) or ""
                    end_time = get_text(time_span, "hik:endTime", ns) or ""

                media_desc = item.find("hik:mediaSegmentDescriptor", ns)
                playback_uri = ""
                if media_desc is not None:
                    playback_uri = get_text(media_desc, "hik:playbackURI", ns) or ""

                items.append({
                    "index": idx,
                    "track_id": track_id,
                    "start_time": start_time,
                    "end_time": end_time,
                    "playback_uri": playback_uri,
                })
        
        return {
            "num_of_matches": num_of_matches,
            "items": items,
        }
    
    except ET.ParseError as e:
        raise ValueError(f"XML解析失败: {e}")
