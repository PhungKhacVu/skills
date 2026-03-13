import pytest
import sys
import os
from unittest.mock import MagicMock

# Mock anthropic and mcp modules before importing evaluation
sys.modules["anthropic"] = MagicMock()
sys.modules["mcp"] = MagicMock()
# Also mock connections as it might be imported
sys.modules["connections"] = MagicMock()

# Add the directory containing evaluation.py to sys.path
sys.path.append(os.path.join(os.getcwd(), "skills", "mcp-builder", "scripts"))

from evaluation import extract_xml_content

def test_extract_xml_content_basic():
    text = "<response>42</response>"
    assert extract_xml_content(text, "response") == "42"

def test_extract_xml_content_multiple_tags():
    text = "<response>first</response><response>last</response>"
    # The function is designed to return the last match
    assert extract_xml_content(text, "response") == "last"

def test_extract_xml_content_whitespace():
    text = "<summary>  Some summary text  \n\n </summary>"
    assert extract_xml_content(text, "summary") == "Some summary text"

def test_extract_xml_content_missing_tag():
    text = "<other>data</other>"
    assert extract_xml_content(text, "response") is None

def test_extract_xml_content_empty_tag():
    text = "<response></response>"
    assert extract_xml_content(text, "response") == ""

def test_extract_xml_content_dotall():
    text = "<feedback>Line 1\nLine 2</feedback>"
    assert extract_xml_content(text, "feedback") == "Line 1\nLine 2"

def test_extract_xml_content_nested():
    text = "<response><inner>value</inner></response>"
    assert extract_xml_content(text, "response") == "<inner>value</inner>"

def test_extract_xml_content_no_match():
    text = "Just some text without tags"
    assert extract_xml_content(text, "response") is None
