# 🏥 Intelligent Ethiopian Medical Business Analytics Platform

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-13+-green.svg)](https://www.postgresql.org/)
[![dbt](https://img.shields.io/badge/dbt-1.0+-orange.svg)](https://www.getdbt.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-teal.svg)](https://fastapi.tiangolo.com/)
[![Docker](https://img.shields.io/badge/Docker-20.0+-blue.svg)](https://www.docker.com/)

> **Enterprise-grade data pipeline for Ethiopian medical product market intelligence**

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Quick Start](#quick-start)
- [Project Structure](#project-structure)
- [Installation & Setup](#installation--setup)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Data Pipeline](#data-pipeline)
- [Contributing](#contributing)
- [License](#license)

## 🎯 Overview

The Intelligent Ethiopian Medical Business Analytics Platform is a comprehensive data engineering solution designed to extract, transform, and analyze medical product data from Ethiopian Telegram channels. This platform provides actionable business intelligence for pharmaceutical companies, healthcare providers, and market analysts.

### 🎯 Business Objectives

- **Market Intelligence**: Identify top-performing medical products and market trends
- **Channel Analysis**: Understand posting patterns and engagement across different channels
- **Product Detection**: Automatically detect and categorize medical products in images
- **Competitive Analysis**: Monitor pricing and availability across channels
- **Trend Forecasting**: Analyze daily/weekly posting patterns for predictive insights

### 🔍 Key Questions Answered

- What are the top 10 most frequently mentioned medical products?
- How do prices and availability vary across different channels?
- Which channels have the highest visual content engagement?
- What are the daily and weekly trends in posting volume?
- Which products show seasonal demand patterns?

## 🏗️ Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Telegram     │    │   PostgreSQL    │    │   FastAPI       │
│   Channels     │───▶│   Data          │───▶│   Analytics     │
│                │    │   Warehouse     │    │   API           │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Telethon      │    │   dbt           │    │   Streamlit     │
│   Scraper       │    │   Transformations│   │   Dashboard     │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │
         ▼                       ▼
┌─────────────────┐    ┌─────────────────┐
│   YOLO Object   │    │   Data Marts    │
│   Detection     │    │   (Star Schema) │
└─────────────────┘    └─────────────────┘
```

## ✨ Features

- **🔍 Intelligent Data Extraction**: Automated Telegram channel scraping with rate limiting and error handling
- **🖼️ Computer Vision**: YOLO-based object detection for medical product identification
- **📊 Modern Data Stack**: dbt-powered transformations with star schema modeling
- **🚀 High-Performance API**: FastAPI-based analytics endpoints with automatic documentation
- **📈 Interactive Dashboard**: Real-time visualization of key metrics and trends
- **🐳 Containerized**: Docker-based deployment for consistent environments
- **📝 Comprehensive Logging**: Detailed audit trails and error tracking

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Docker & Docker Compose
- PostgreSQL 13+
- Git

### 1. Clone Repository

```bash
git clone https://github.com/gworku/Intelligent_Ethiopian_Medical_Business_peplines.git
cd Intelligent_Ethiopian_Medical_Business_peplines
```

### 2. Environment Configuration

Create a `.env` file in the root directory:

```env
# Telegram API Configuration
TELEGRAM_API_ID=your_telegram_api_id
TELEGRAM_API_HASH=your_telegram_api_hash
TELEGRAM_PHONE_NUMBER=+251912345678

# Database Configuration
DB_HOST=db
DB_PORT=5432
DB_NAME=medicaldb
DB_USER=postgres
DB_PASSWORD=postgres

# Application Configuration
ENVIRONMENT=development
LOG_LEVEL=INFO
```

### 3. Launch with Docker

```bash
# Start all services
docker-compose up --build -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f
```

### 4. Access Services

- **FastAPI**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Dashboard**: http://localhost:8501
- **Database**: localhost:5432

## 📁 Project Structure

```
Intelligent_Ethiopian_Medical_Business_peplines/
├── 📊 kara_medical_project/          # dbt data transformation project
│   ├── models/                       # Data models and transformations
│   ├── macros/                       # Reusable SQL macros
│   ├── tests/                        # Data quality tests
│   └── dbt_project.yml              # dbt configuration
├── 🐍 src/                          # Python source code
│   ├── ingestion.py                 # Data ingestion pipeline
│   ├── telegram_scraper.py          # Telegram channel scraper
│   └── YOLO_object_detection.py    # Computer vision pipeline
├── 📓 notebooks/                    # Jupyter notebooks for analysis
├── 🚀 My-project/                   # FastAPI application
│   ├── main.py                      # FastAPI entry point
│   ├── database.py                  # Database connection
│   ├── models.py                    # SQLAlchemy models
│   ├── schemas.py                   # Pydantic schemas
│   └── crud.py                      # Business logic
├── 🐳 docker-compose.yml            # Multi-service orchestration
├── 🐳 Dockerfile                    # Application container
├── 📋 requirements.txt              # Python dependencies
└── 📚 README.md                     # This file
```

## ⚙️ Installation & Setup

### Manual Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install dbt
pip install dbt-postgres

# Configure dbt
cp kara_medical_project/profiles.yml.example kara_medical_project/profiles.yml
# Edit profiles.yml with your database credentials
```

### Database Setup

```bash
# Create database
createdb medicaldb

# Run dbt models
cd kara_medical_project
dbt run
dbt test
```

## 📖 Usage

### 1. Data Scraping

```bash
# Scrape specific channel
python src/telegram_scraper.py --channel chemed --days_back 7

# Scrape all configured channels
python src/telegram_scraper.py --all-channels
```

### 2. Data Transformation

```bash
cd kara_medical_project

# Run all transformations
dbt run

# Run specific models
dbt run --select staging+

# Test data quality
dbt test

# Generate documentation
dbt docs generate
dbt docs serve
```

### 3. Object Detection

```bash
# Process images with YOLO
python src/YOLO_object_detection.py --input-dir data/raw/images --output-dir data/processed
```

### 4. API Usage

```bash
# Start FastAPI server
cd My-project
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Test endpoints
curl http://localhost:8000/api/health
curl http://localhost:8000/api/reports/top-products?limit=5
```

## 🔌 API Documentation

### Core Endpoints

| Endpoint | Method | Description | Parameters |
|----------|--------|-------------|------------|
| `/api/health` | GET | Service health check | None |
| `/api/reports/top-products` | GET | Top mentioned products | `limit` (int) |
| `/api/channels/{name}/activity` | GET | Channel posting activity | `name` (string) |
| `/api/search/messages` | GET | Message search | `query` (string) |
| `/api/analytics/trends` | GET | Posting trends | `period` (daily/weekly) |

### Example API Calls

```bash
# Get top 10 products
curl "http://localhost:8000/api/reports/top-products?limit=10"

# Search for specific product
curl "http://localhost:8000/api/search/messages?query=paracetamol"

# Get channel activity
curl "http://localhost:8000/api/channels/chemed/activity"
```

## 🔄 Data Pipeline

### 1. **Extract (E)**
- **Source**: Ethiopian medical Telegram channels
- **Tool**: Telethon (Python Telegram client)
- **Output**: Raw JSON files with message metadata and media

### 2. **Load (L)**
- **Target**: PostgreSQL staging tables
- **Process**: Incremental loading with deduplication
- **Storage**: Partitioned by date and channel

### 3. **Transform (T)**
- **Tool**: dbt (data build tool)
- **Models**: Staging → Intermediate → Marts
- **Schema**: Star schema with dimensions and facts

### 4. **Enrich**
- **Tool**: YOLOv8 object detection
- **Purpose**: Identify medical products in images
- **Output**: Enriched metadata with product classifications

### 5. **Serve**
- **API**: FastAPI endpoints for analytics
- **Dashboard**: Streamlit-based visualization
- **Access**: RESTful API with automatic documentation

## 🛠️ Technology Stack

### Backend & Data
- **Language**: Python 3.11+
- **Framework**: FastAPI
- **Database**: PostgreSQL 13+
- **ORM**: SQLAlchemy
- **Data Pipeline**: dbt
- **Validation**: Pydantic

### AI & ML
- **Object Detection**: YOLOv8
- **Computer Vision**: OpenCV, PIL
- **Data Processing**: Pandas, NumPy

### Infrastructure
- **Containerization**: Docker, Docker Compose
- **API Documentation**: Swagger/OpenAPI
- **Logging**: Python logging with structured output
- **Configuration**: Environment variables with dotenv

### Development Tools
- **Version Control**: Git
- **Code Quality**: Black, Flake8
- **Testing**: pytest
- **Notebooks**: Jupyter

## 📊 Data Models

### Star Schema Design

```
                    ┌─────────────────┐
                    │   dim_dates     │
                    │   (Date Key)    │
                    └─────────────────┘
                            │
                            │
┌─────────────────┐         │         ┌─────────────────┐
│ dim_channels    │─────────┼─────────│ fct_messages    │
│ (Channel Info)  │         │         │ (Message Facts) │
└─────────────────┘         │         └─────────────────┘
                            │
                            │
                    ┌─────────────────┐
                    │fct_detections   │
                    │(Object Data)    │
                    └─────────────────┘
```

### Key Tables

- **`dim_channels`**: Channel metadata and statistics
- **`dim_dates`**: Calendar dimensions for time-based analysis
- **`fct_messages`**: Message facts with engagement metrics
- **`fct_image_detections`**: YOLO detection results

## 🚀 Performance & Scalability

### Optimization Features
- **Incremental Processing**: Only process new/changed data
- **Partitioning**: Date-based partitioning for large datasets
- **Indexing**: Strategic database indexing for query performance
- **Caching**: API response caching for frequently accessed data
- **Connection Pooling**: Efficient database connection management

### Monitoring
- **Health Checks**: Automated service health monitoring
- **Performance Metrics**: Query execution time tracking
- **Error Tracking**: Comprehensive error logging and alerting
- **Resource Usage**: Memory and CPU utilization monitoring

## 🤝 Contributing

We welcome contributions! Please follow these steps:

1. **Fork** the repository
2. **Create** a feature branch (`git checkout -b feature/amazing-feature`)
3. **Commit** your changes (`git commit -m 'Add amazing feature'`)
4. **Push** to the branch (`git push origin feature/amazing-feature`)
5. **Open** a Pull Request

### Development Setup

```bash
# Install development dependencies
pip install -r requirements-dev.txt

# Run tests
pytest

# Code formatting
black src/
flake8 src/
```

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 📞 Support & Contact

- **Issues**: [GitHub Issues](https://github.com/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines/issues)
- **Documentation**: [Wiki](https://github.com/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines/wiki)
- **Email**: support@yourcompany.com

## 🙏 Acknowledgments

- **Telegram**: For providing the API platform
- **dbt**: For the excellent data transformation framework
- **FastAPI**: For the modern, fast web framework
- **YOLO**: For the state-of-the-art object detection

---

<div align="center">

**Built with ❤️ for the Ethiopian Medical Community**

[![GitHub stars](https://img.shields.io/github/stars/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines)](https://github.com/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines/stargazers)
[![GitHub forks](https://img.shields.io/github/forks/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines)](https://github.com/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines/network)
[![GitHub issues](https://img.shields.io/github/issues/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines)](https://github.com/Devops_PC/Intelligent_Ethiopian_Medical_Business_peplines/issues)

</div>

