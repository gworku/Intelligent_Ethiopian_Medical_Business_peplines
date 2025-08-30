#!/usr/bin/env python3
"""
Demo Script for Intelligent Ethiopian Medical Business Pipelines

This is a simple demonstration script to show the basic functionality
of the medical business analytics platform.
"""

import asyncio
from datetime import datetime
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()

def display_welcome():
    """Display welcome message."""
    welcome_text = Text("🏥 Intelligent Ethiopian Medical Business Pipelines", style="bold blue")
    subtitle = Text("Revolutionizing Healthcare Through Technology", style="italic green")
    
    panel = Panel(
        f"{welcome_text}\n\n{subtitle}\n\n"
        "This platform provides intelligent solutions for:\n"
        "• Medical product analytics\n"
        "• Patient management systems\n"
        "• Supply chain optimization\n"
        "• Data-driven healthcare insights",
        title="Welcome to the Future of Ethiopian Healthcare",
        border_style="blue"
    )
    
    console.print(panel)

def display_features():
    """Display key features."""
    features_table = Table(title="🚀 Key Platform Features")
    features_table.add_column("Feature", style="cyan", no_wrap=True)
    features_table.add_column("Description", style="green")
    features_table.add_column("Status", style="yellow")
    
    features = [
        ("YOLO Object Detection", "AI-powered medical product recognition", "✅ Ready"),
        ("Telegram Scraper", "Medical business channel monitoring", "✅ Ready"),
        ("Database Integration", "PostgreSQL with advanced analytics", "✅ Ready"),
        ("FastAPI Backend", "High-performance REST API", "✅ Ready"),
        ("Data Analytics", "Business intelligence dashboards", "🔄 In Development"),
        ("Mobile App", "Patient and staff mobile interface", "📋 Planned"),
        ("ML Models", "Predictive healthcare analytics", "📋 Planned")
    ]
    
    for feature, description, status in features:
        features_table.add_row(feature, description, status)
    
    console.print(features_table)

def display_tech_stack():
    """Display technology stack."""
    tech_table = Table(title="🛠️ Technology Stack")
    tech_table.add_column("Category", style="cyan")
    tech_table.add_column("Technologies", style="green")
    
    tech_stack = [
        ("Backend", "Python, FastAPI, SQLAlchemy"),
        ("Database", "PostgreSQL, Redis"),
        ("AI/ML", "YOLOv8, OpenCV, TensorFlow"),
        ("Frontend", "React, TypeScript"),
        ("DevOps", "Docker, Kubernetes, CI/CD"),
        ("Monitoring", "Prometheus, Grafana")
    ]
    
    for category, tech in tech_stack:
        tech_table.add_row(category, tech)
    
    console.print(tech_table)

def display_roadmap():
    """Display development roadmap."""
    roadmap_table = Table(title="📈 Development Roadmap")
    roadmap_table.add_column("Phase", style="cyan")
    roadmap_table.add_column("Timeline", style="yellow")
    roadmap_table.add_column("Goals", style="green")
    
    roadmap = [
        ("Phase 1", "Q1 2024", "Core infrastructure & basic APIs"),
        ("Phase 2", "Q2 2024", "Advanced analytics & ML models"),
        ("Phase 3", "Q3 2024", "Mobile applications & user interface"),
        ("Phase 4", "Q4 2024", "Production deployment & scaling"),
        ("Phase 5", "Q1 2025", "Advanced AI features & optimization")
    ]
    
    for phase, timeline, goals in roadmap:
        roadmap_table.add_row(phase, timeline, goals)
    
    console.print(roadmap_table)

def display_contact():
    """Display contact information."""
    contact_panel = Panel(
        "📧 Email: gworku3654@gmail.com\n"
        "🌐 GitHub: github.com/gworku\n"
        "🏢 Project: Intelligent Ethiopian Medical Business Pipelines\n"
        "📍 Location: Ethiopia\n\n"
        "Ready to transform Ethiopian healthcare together!",
        title="Contact Information",
        border_style="green"
    )
    
    console.print(contact_panel)

async def main():
    """Main demo function."""
    console.clear()
    
    # Display all sections
    display_welcome()
    console.print("\n")
    
    display_features()
    console.print("\n")
    
    display_tech_stack()
    console.print("\n")
    
    display_roadmap()
    console.print("\n")
    
    display_contact()
    
    # Show current status
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    status_panel = Panel(
        f"🟢 System Status: Running\n"
        f"⏰ Last Updated: {current_time}\n"
        f"🐍 Python Version: 3.13\n"
        f"🚀 Ready to run advanced features!",
        title="System Status",
        border_style="green"
    )
    
    console.print(status_panel)
    
    console.print("\n🎉 Demo completed successfully! Your Ethiopian Medical Business Pipelines are ready to run!")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n👋 Demo interrupted. Thank you for exploring the platform!")
    except Exception as e:
        console.print(f"\n❌ Error running demo: {str(e)}")
        console.print("This might be due to missing dependencies. Check the requirements files.")
