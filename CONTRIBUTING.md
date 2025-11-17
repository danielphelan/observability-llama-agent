# Contributing to Observability Insights Agent

Thank you for your interest in contributing to the Observability Insights Agent! This document provides guidelines and instructions for contributing.

## Code of Conduct

By participating in this project, you agree to maintain a respectful and inclusive environment for all contributors.

## How to Contribute

### Reporting Bugs

1. Check if the bug has already been reported in the Issues section
2. If not, create a new issue with:
   - A clear, descriptive title
   - Steps to reproduce the issue
   - Expected behavior vs. actual behavior
   - Your environment (OS, Python version, etc.)
   - Relevant logs or error messages

### Suggesting Enhancements

1. Check if the enhancement has already been suggested
2. Create a new issue with:
   - A clear, descriptive title
   - Detailed description of the proposed feature
   - Use cases and benefits
   - Any potential drawbacks or considerations

### Pull Requests

1. **Fork the repository** and create a branch from `main`

2. **Make your changes**:
   - Follow the existing code style
   - Add tests for new functionality
   - Update documentation as needed

3. **Ensure tests pass**:
   ```bash
   pytest tests/
   ```

4. **Format your code**:
   ```bash
   black src/
   flake8 src/
   mypy src/
   ```

5. **Commit your changes**:
   - Use clear, descriptive commit messages
   - Reference any related issues

6. **Push to your fork** and submit a pull request

7. **Wait for review**:
   - Address any feedback from reviewers
   - Make requested changes if needed

## Development Setup

1. Clone your fork:
   ```bash
   git clone https://github.com/yourusername/observability-llama-agent.git
   cd observability-llama-agent
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install development dependencies:
   ```bash
   pip install -e ".[dev]"
   ```

4. Install pre-commit hooks:
   ```bash
   pre-commit install
   ```

## Code Style

- Follow PEP 8 guidelines
- Use type hints for function parameters and return values
- Write docstrings for all public functions and classes
- Keep functions focused and concise
- Use meaningful variable and function names

Example:
```python
def analyze_metric(
    metric_name: str,
    points: List[Tuple[float, float]],
    threshold: float,
) -> Dict[str, Any]:
    """
    Analyze a metric for anomalies.

    Args:
        metric_name: Name of the metric to analyze
        points: List of (timestamp, value) tuples
        threshold: Anomaly detection threshold

    Returns:
        Dictionary containing analysis results
    """
    # Implementation here
    pass
```

## Testing

- Write unit tests for new functionality
- Ensure existing tests pass
- Aim for high test coverage
- Use pytest fixtures for common test setup

Example:
```python
import pytest
from src.utils.anomaly_detector import AnomalyDetector

def test_anomaly_detection():
    detector = AnomalyDetector()
    points = [(1.0, 50.0), (2.0, 75.0), (3.0, 95.0)]

    anomalies = detector.detect_static_anomalies(
        "cpu_utilization",
        points,
    )

    assert len(anomalies) == 1
    assert anomalies[0].severity == "critical"
```

## Documentation

- Update README.md for user-facing changes
- Add docstrings to all new functions and classes
- Update configuration examples if needed
- Include inline comments for complex logic

## Project Structure

- `src/agent/`: Main agent code
- `src/mcp_servers/`: MCP server integrations
- `src/workflows/`: Analysis workflows
- `src/utils/`: Utility functions
- `src/models/`: Data models
- `config/`: Configuration files
- `tests/`: Test files
- `docs/`: Documentation

## Questions?

If you have questions, feel free to:
- Open an issue for discussion
- Reach out to the maintainers
- Check existing issues and pull requests

Thank you for contributing!
