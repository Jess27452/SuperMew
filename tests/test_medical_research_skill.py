from pathlib import Path

from backend.skills import SkillAccess, SkillRegistry
from backend.tools.catalog import build_default_tool_registry
from backend.tools.registry import ToolExposure


def test_medical_research_skill_uses_existing_registry():
    tools = build_default_tool_registry()
    descriptor = tools.descriptor("search_pubmed")
    assert descriptor is not None
    assert descriptor.network_policy == "restricted"
    assert descriptor.resource_scope == "public-web"
    assert descriptor.required_secrets == frozenset()
    assert tools.exposure("search_pubmed") == ToolExposure.DEFERRED

    registry = SkillRegistry.load(Path(__file__).resolve().parents[1] / "skills", tools.names)
    skill = registry.activate(
        "medical-research", SkillAccess(roles=frozenset({"user"})), "explicit_slash"
    )
    assert skill.allowed_tools == frozenset({"search_pubmed", "search_knowledge_base"})
