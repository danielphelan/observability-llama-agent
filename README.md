# Observability Insights Agent

An intelligent AI agent built on the Llama Stack framework that provides deep observability insights by autonomously analyzing Datadog metrics and ELK logs. The agent detects anomalies, predicts future capacity issues, correlates performance degradation with deployments, and generates actionable reports for daily health, weekly summaries, and monthly capacity planning.

## Features

- **Proactive Issue Detection**: Predict capacity and performance issues 2-4 weeks in advance
- **Automated Anomaly Detection**: Static and dynamic ML-based anomaly detection
- **Deployment Correlation**: Automatically correlate performance issues with code deployments
- **Cost Optimization**: Identify AWS resource optimization opportunities
- **Intelligent Reporting**: Generate daily, weekly, and monthly reports with actionable insights
- **Multi-Model AI**: Dynamic routing between Ollama models optimized for different tasks

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│              Observability Insights Agent                │
├─────────────────────────────────────────────────────────┤
│  Llama Stack Framework (Orchestration Layer)            │
│    ├── Agent Runtime                                     │
│    ├── Memory & Context Management                      │
│    ├── Tool Integration Layer                           │
│    └── Reasoning Engine                                 │
├─────────────────────────────────────────────────────────┤
│  LLM Provider: Ollama (Local Model Execution)           │
│    ├── deepseek-coder-v2 (33B) - Deep analysis         │
│    ├── codellama (13B) - Anomaly detection             │
│    └── llama3.1 (8B) - Reporting/summaries             │
├─────────────────────────────────────────────────────────┤
│  MCP Servers (Model Context Protocol)                   │
│    ├── Datadog MCP Server                              │
│    ├── ELK MCP Server                                  │
│    └── GitHub MCP Server                               │
├─────────────────────────────────────────────────────────┤
│  External Systems                                        │
│    ├── Datadog (Metrics)                               │
│    ├── ELK Stack (Logs)                                │
│    └── AWS (Cost Analysis)                             │
└─────────────────────────────────────────────────────────┘
```

## Installation

### Prerequisites

- Python 3.10 or higher
- Ollama installed and running (https://ollama.ai/)
- Access to:
  - Datadog API (API key and App key)
  - Elasticsearch/ELK Stack
  - GitHub (for deployment correlation)
  - AWS (for cost optimization)

### Quick Start

1. **Clone the repository**:
```bash
git clone https://github.com/yourusername/observability-llama-agent.git
cd observability-llama-agent
```

2. **Install dependencies**:
```bash
pip install -e .
```

3. **Install Ollama models**:
```bash
ollama pull deepseek-coder-v2
ollama pull codellama
ollama pull llama3.1
```

4. **Configure environment variables**:
```bash
cp .env.example .env
# Edit .env with your credentials
```

Required environment variables:
```bash
# Ollama
OLLAMA_URL=http://localhost:11434

# Datadog
DATADOG_API_KEY=your_api_key
DATADOG_APP_KEY=your_app_key
DATADOG_SITE=datadoghq.com

# Elasticsearch
ELASTICSEARCH_URL=http://localhost:9200
ELASTICSEARCH_USERNAME=elastic
ELASTICSEARCH_PASSWORD=your_password

# GitHub
GITHUB_TOKEN=your_github_token
GITHUB_ORG=your_organization

# AWS
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
```

## Usage

### Command Line Interface

The agent provides a CLI for manual execution:

#### Daily Health Analysis
Analyzes the last 24 hours of system health:

```bash
obs-agent daily --lookback-hours 24 --repos org/repo1 org/repo2 --format markdown
```

Options:
- `--lookback-hours`: Hours to analyze (default: 24)
- `--repos`: GitHub repositories to check for deployments
- `--format`: Output format (markdown, html, json)

#### Weekly Reporting
Generates a weekly summary report:

```bash
obs-agent weekly --format markdown
```

#### Monthly Capacity Planning
Forecasts capacity needs for the next 6 months:

```bash
obs-agent monthly --lookback-days 90 --forecast-weeks 24 --format markdown
```

Options:
- `--lookback-days`: Days of historical data (default: 90)
- `--forecast-weeks`: Weeks to forecast (default: 24)

#### Cost Optimization
Analyzes AWS resources for cost savings:

```bash
obs-agent cost
```

### Automated Execution with GitHub Actions

The agent includes GitHub Actions workflows for automated execution:

- **Daily Health Check**: Runs daily at 9:00 AM UTC
- **Weekly Report**: Runs every Monday at 10:00 AM UTC
- **Monthly Capacity Planning**: Runs on the 1st of each month at 11:00 AM UTC
- **Cost Optimization**: Runs weekly on Fridays at 2:00 PM UTC

#### Setup GitHub Actions

1. Add required secrets to your repository:
   - `DATADOG_API_KEY`
   - `DATADOG_APP_KEY`
   - `ELASTICSEARCH_URL`
   - `ELASTICSEARCH_USERNAME`
   - `ELASTICSEARCH_PASSWORD`
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
   - `AWS_REGION`

2. Enable GitHub Actions in your repository

3. The workflows will run automatically based on the schedule

## Configuration

### Anomaly Detection

Configure thresholds in `config/anomaly_detection.yaml`:

```yaml
static_thresholds:
  cpu_utilization:
    warning: 75.0
    critical: 90.0
    evaluation_window_minutes: 5

dynamic_anomaly_detection:
  method: seasonal_decomposition
  seasonality_period: 168  # 1 week in hours
  confidence_interval: 0.95
```

### Llama Stack

Configure models and agent behavior in `config/llama_config.yaml`:

```yaml
models:
  model_definitions:
    - model_id: deepseek-coder-v2
      use_cases: [capacity_planning, cost_optimization]

    - model_id: codellama
      use_cases: [anomaly_detection, daily_health_analysis]

    - model_id: llama3.1
      use_cases: [generate_report]
```

## Reports

Reports are generated in the `reports/` directory:

### Daily Health Report
- Overall health score (0-100)
- Detected anomalies with severity levels
- Top errors from logs
- Metrics summary (CPU, memory, latency, etc.)
- Deployment correlations
- Actionable recommendations

### Weekly Report
- Health trend analysis (improving/declining/stable)
- Recurring issues
- Top services by errors
- Performance trends
- Cost optimization summary
- Executive summary

### Monthly Capacity Report
- Capacity forecasts for key resources
- Projected exhaustion dates
- Growth trends
- Scaling recommendations
- Budget projections

## Development

### Project Structure

```
observability-llama-agent/
├── src/
│   ├── agent/              # Main agent entry point
│   ├── mcp_servers/        # MCP server integrations
│   │   ├── datadog_server.py
│   │   ├── elk_server.py
│   │   └── github_server.py
│   ├── workflows/          # Analysis workflows
│   │   ├── daily_health_workflow.py
│   │   ├── weekly_reporting_workflow.py
│   │   └── monthly_capacity_workflow.py
│   ├── utils/              # Utilities
│   │   ├── anomaly_detector.py
│   │   ├── cost_optimizer.py
│   │   └── report_generator.py
│   └── models/             # Data models
├── config/                 # Configuration files
├── tests/                  # Unit tests
├── .github/workflows/      # GitHub Actions
└── reports/                # Generated reports
```

### Running Tests

```bash
pytest tests/
```

### Code Quality

```bash
# Format code
black src/

# Lint
flake8 src/

# Type checking
mypy src/
```

## Metrics Collected

### Infrastructure Metrics
- CPU Utilization
- Memory Usage & Available
- Disk Usage & I/O
- Network Throughput

### Application Metrics
- Request Latency (p50, p95, p99)
- Request Rate
- Error Rate
- Apdex Score

### AWS Metrics
- EC2 CPU Credits
- RDS Connections & Storage
- ELB Request Count
- Lambda Invocations & Duration

## Anomaly Detection

The agent uses two complementary approaches:

### Static Thresholds
- Pre-defined warning and critical thresholds
- Immediate alerts for known critical conditions
- Configurable evaluation windows

### Dynamic ML-Based Detection
- Statistical anomaly detection (Z-score)
- Seasonal decomposition for trend analysis
- Automatic baseline calculation
- Adapts to changing patterns

## Cost Optimization

Identifies opportunities in:
- **Underutilized EC2 Instances**: Low CPU usage over time
- **Undersized RDS Instances**: Low connection or storage utilization
- **Unattached EBS Volumes**: Volumes not attached to instances
- **Rightsizing Recommendations**: Instance type optimization

## Troubleshooting

### Ollama Connection Issues
```bash
# Check Ollama is running
ollama list

# Start Ollama service
ollama serve
```

### Datadog API Errors
- Verify API and App keys are correct
- Check API rate limits
- Ensure correct Datadog site (datadoghq.com, datadoghq.eu, etc.)

### Elasticsearch Connection Issues
- Verify Elasticsearch is accessible
- Check authentication credentials
- Ensure correct index patterns

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
- Open an issue in GitHub
- Contact: devops@yourorg.com

## Roadmap

- [ ] Integration with additional monitoring platforms (Prometheus, New Relic)
- [ ] Machine learning-based capacity forecasting
- [ ] Automatic remediation workflows
- [ ] Slack/Teams integration for notifications
- [ ] Interactive dashboard UI
- [ ] Multi-cloud support (Azure, GCP)

## Acknowledgments

- Built with [Llama Stack](https://github.com/meta-llama/llama-stack)
- Powered by [Ollama](https://ollama.ai/)
- Integrations via [Model Context Protocol (MCP)](https://modelcontextprotocol.io/)
