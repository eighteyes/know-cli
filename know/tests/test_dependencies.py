"""
Tests for dependency management.
"""

import pytest
import json
import tempfile
from pathlib import Path

from src import GraphManager, DependencyManager


@pytest.fixture
def sample_graph():
    """Create a sample graph for testing.

    Uses singular entity types and dependency edges that are valid under the
    current dependency rules:
        user -> objective -> feature -> action -> component
        feature -> acceptance-criterion (reference)
    """
    return {
        "meta": {
            "project": {"name": "Test Project"}
        },
        "entities": {
            "user": {
                "owner": {"name": "Owner", "description": "System owner"}
            },
            "objective": {
                "manage-fleet": {"name": "Manage Fleet", "description": "Manage vehicle fleet"}
            },
            "feature": {
                "vehicle-tracking": {"name": "Vehicle Tracking", "description": "Track vehicles"}
            },
            "action": {
                "show-map": {"name": "Show Map", "description": "Render the map"}
            },
            "component": {
                "map-view": {"name": "Map View", "description": "Map display"}
            }
        },
        "references": {
            "acceptance-criterion": {
                "track-accuracy": {"description": "Location accuracy within 10m"}
            }
        },
        "graph": {
            "user:owner": {
                "depends_on": ["objective:manage-fleet"]
            },
            "objective:manage-fleet": {
                "depends_on": ["feature:vehicle-tracking"]
            },
            "feature:vehicle-tracking": {
                "depends_on": ["action:show-map", "acceptance-criterion:track-accuracy"]
            },
            "action:show-map": {
                "depends_on": ["component:map-view"]
            },
            "component:map-view": {
                "depends_on": []
            }
        }
    }


@pytest.fixture
def temp_graph_file(sample_graph):
    """Create a temporary graph file."""
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.json') as f:
        json.dump(sample_graph, f)
        temp_path = f.name

    yield temp_path

    # Cleanup
    Path(temp_path).unlink()


def test_get_dependencies(temp_graph_file):
    """Test getting direct dependencies."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Test direct dependencies
    result = deps.get_dependencies("feature:vehicle-tracking")
    assert "action:show-map" in result
    assert "acceptance-criterion:track-accuracy" in result
    assert len(result) == 2


def test_get_dependents(temp_graph_file):
    """Test getting dependents."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Test what depends on a feature
    result = deps.get_dependents("feature:vehicle-tracking")
    assert "objective:manage-fleet" in result


def test_dependency_validation(temp_graph_file):
    """Test dependency validation."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Valid dependencies (singular entity types)
    assert deps.is_valid_dependency("feature", "action")
    assert deps.is_valid_dependency("action", "component")

    # Invalid dependencies
    assert not deps.is_valid_dependency("component", "feature")
    assert not deps.is_valid_dependency("user", "component")


def test_cycle_detection(temp_graph_file):
    """Test cycle detection."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # No cycles initially
    cycles = deps.detect_cycles()
    assert len(cycles) == 0

    # Add a cycle
    data = graph.load()
    data['graph']['component:map-view']['depends_on'] = ['feature:vehicle-tracking']
    graph.save(data)

    # Should detect cycle
    cycles = deps.detect_cycles()
    assert len(cycles) > 0


def test_topological_sort(temp_graph_file):
    """Test topological sorting."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    order = deps.topological_sort()

    # Map view should come before the action that uses it
    map_idx = order.index('component:map-view')
    action_idx = order.index('action:show-map')
    assert map_idx < action_idx

    # Action should come before the feature
    tracking_idx = order.index('feature:vehicle-tracking')
    assert action_idx < tracking_idx

    # Vehicle tracking should come before manage fleet
    fleet_idx = order.index('objective:manage-fleet')
    assert tracking_idx < fleet_idx


def test_add_dependency(temp_graph_file):
    """Test adding dependencies."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Add valid dependency
    success, error = deps.add_dependency(
        "feature:vehicle-tracking",
        "action:show-map",
        validate=True
    )
    assert success
    assert error is None

    # Try invalid dependency
    success, error = deps.add_dependency(
        "component:map-view",
        "feature:vehicle-tracking",
        validate=True
    )
    assert not success
    assert error is not None


def test_remove_dependency(temp_graph_file):
    """Test removing dependencies."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Remove existing dependency
    result = deps.remove_dependency(
        "feature:vehicle-tracking",
        "action:show-map"
    )
    assert result

    # Verify it's gone
    dependencies = deps.get_dependencies("feature:vehicle-tracking")
    assert "action:show-map" not in dependencies


def test_suggest_connections(temp_graph_file):
    """Test connection suggestions."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Get suggestions for a feature
    suggestions = deps.suggest_connections("feature:vehicle-tracking")

    # Should suggest valid dependency types
    assert isinstance(suggestions, dict)
    # Features can depend on actions and workflows
    assert "action" in suggestions or "workflow" in suggestions


def test_allowed_targets(temp_graph_file):
    """Test getting allowed targets."""
    graph = GraphManager(temp_graph_file)
    deps = DependencyManager(graph)

    # Features can depend on actions
    allowed = deps.get_allowed_targets("feature")
    assert "action" in allowed

    # Users can depend on objectives
    allowed = deps.get_allowed_targets("user")
    assert "objective" in allowed


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
