"""
conftest.py — pytest shared fixtures for Docling NLP Demo tests
"""
import pytest
from pathlib import Path


@pytest.fixture(scope="session")
def project_root() -> Path:
    """Return the project root directory."""
    return Path(__file__).parent.parent


@pytest.fixture
def sample_text() -> str:
    """Return a representative English text for NLP testing."""
    return (
        "France (French: [fʁɑ̃s] Listen), officially the French Republic "
        "(French: République française [ʁepyblik fʁɑ̃sɛz]),[14] is a country "
        "located primarily in Western Europe. It also includes overseas regions "
        "and territories in the Americas and the Atlantic, Pacific and Indian "
        "Oceans,[XII] giving it one of the largest discontiguous exclusive "
        "economic zones in the world."
    )


@pytest.fixture
def sample_multiline_text() -> str:
    """Multi-paragraph text for chunk-splitting tests."""
    return (
        "Artificial intelligence (AI) is transforming industries worldwide.\n\n"
        "Machine learning enables systems to learn from data without explicit programming.\n\n"
        "Deep neural networks have achieved remarkable results in computer vision and NLP.\n\n"
        "Applications include medical diagnosis, autonomous vehicles, and natural language processing."
    )
