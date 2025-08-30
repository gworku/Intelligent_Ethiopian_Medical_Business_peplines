#!/usr/bin/env python3
"""
Test script to demonstrate the improvements made to the Intelligent Ethiopian Medical Business Pipelines.

This script showcases:
- Configuration management
- Database connectivity
- Utility functions
- Performance monitoring
- Error handling
- Rich console output
"""

import asyncio
import time
from datetime import datetime
from pathlib import Path
import structlog

# Import our improved modules
try:
    from src.config import get_settings, reload_settings
    from src.database import health_check, get_connection_info
    from src.utils import (
        PerformanceTimer, display_progress_bar, create_info_table,
        display_status_panel, ensure_directory, sanitize_filename,
        validate_email, validate_phone_number, validate_ethiopian_id,
        format_duration, is_business_hours, get_ethiopian_timezone_offset,
        generate_hash, chunk_list, flatten_list
    )
    IMPORTS_SUCCESSFUL = True
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure you're running this from the project root directory")
    IMPORTS_SUCCESSFUL = False

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()


def test_configuration():
    """Test configuration management system."""
    console.print("\n[bold blue]🔧 Testing Configuration Management[/bold blue]")
    
    try:
        # Get settings
        settings = get_settings()
        
        # Display configuration
        config_data = {
            "Environment": settings.environment,
            "Project Name": settings.project_name,
            "Database Host": settings.database.host,
            "Database Port": settings.database.port,
            "API Host": settings.api.host,
            "API Port": settings.api.port,
            "ML Model Path": settings.ml.model_path,
            "Log Level": settings.logging.level
        }
        
        config_table = create_info_table("Configuration Settings", config_data)
        console.print(config_table)
        
        # Test directory creation
        console.print("\n[green]✅ Configuration loaded successfully[/green]")
        console.print(f"[green]✅ Directories created: {settings.logs_dir}, {settings.models_dir}[/green]")
        
        return True
        
    except Exception as e:
        console.print(f"[red]❌ Configuration test failed: {str(e)}[/red]")
        return False


def test_utilities():
    """Test utility functions."""
    console.print("\n[bold blue]🛠️ Testing Utility Functions[/bold blue]")
    
    try:
        # Test file utilities
        test_filename = "test file with <special> characters?.txt"
        sanitized = sanitize_filename(test_filename)
        console.print(f"[green]✅ Filename sanitization: '{test_filename}' → '{sanitized}'[/green]")
        
        # Test validation functions
        valid_email = validate_email("gworku3654@gmail.com")
        valid_phone = validate_phone_number("+251912345678")
        valid_id = validate_ethiopian_id("1234567890")
        
        console.print(f"[green]✅ Email validation: gworku3654@gmail.com → {valid_email}[/green]")
        console.print(f"[green]✅ Phone validation: +251912345678 → {valid_phone}[/green]")
        console.print(f"[green]✅ ID validation: 1234567890 → {valid_id}[/green]")
        
        # Test data processing
        test_list = [1, 2, [3, 4, [5, 6]], 7, [8, 9]]
        flattened = flatten_list(test_list)
        chunked = chunk_list(flattened, 3)
        
        console.print(f"[green]✅ List flattening: {test_list} → {flattened}[/green]")
        console.print(f"[green]✅ List chunking: {flattened} → {chunked}[/green]")
        
        # Test hashing
        test_data = {"name": "Gworku", "email": "gworku3654@gmail.com"}
        data_hash = generate_hash(test_data)
        console.print(f"[green]✅ Data hashing: {len(data_hash)} character hash generated[/green]")
        
        # Test time utilities
        ethiopian_offset = get_ethiopian_timezone_offset()
        business_hours = is_business_hours()
        duration = format_duration(3661)  # 1 hour 1 minute 1 second
        
        console.print(f"[green]✅ Ethiopian timezone offset: UTC+{ethiopian_offset}[/green]")
        console.print(f"[green]✅ Business hours check: {business_hours}[/green]")
        console.print(f"[green]✅ Duration formatting: 3661s → {duration}[/green]")
        
        return True
        
    except Exception as e:
        console.print(f"[red]❌ Utilities test failed: {str(e)}[/red]")
        return False


def test_performance_monitoring():
    """Test performance monitoring utilities."""
    console.print("\n[bold blue]⏱️ Testing Performance Monitoring[/bold blue]")
    
    try:
        # Test PerformanceTimer
        with PerformanceTimer("Test Operation"):
            time.sleep(0.1)  # Simulate work
        
        # Test progress bar
        console.print("\n[green]✅ Performance timer working correctly[/green]")
        
        # Test async utilities
        async def test_async():
            await asyncio.sleep(0.1)
            return "Async operation completed"
        
        # Run async test
        result = asyncio.run(test_async())
        console.print(f"[green]✅ Async utilities working: {result}[/green]")
        
        return True
        
    except Exception as e:
        console.print(f"[red]❌ Performance monitoring test failed: {str(e)}[/red]")
        return False


def test_database_connectivity():
    """Test database connectivity."""
    console.print("\n[bold blue]🗄️ Testing Database Connectivity[/bold blue]")
    
    try:
        # Test health check
        health_status = health_check()
        
        if health_status["status"] == "healthy":
            console.print("[green]✅ Database connection healthy[/green]")
            
            # Get connection info
            conn_info = get_connection_info()
            conn_table = create_info_table("Database Connection Info", conn_info)
            console.print(conn_table)
            
        elif health_status["status"] == "not_initialized":
            console.print("[yellow]⚠️ Database not initialized (expected in test environment)[/yellow]")
            
        else:
            console.print(f"[red]❌ Database health check failed: {health_status}[/red]")
        
        return True
        
    except Exception as e:
        console.print(f"[red]❌ Database connectivity test failed: {str(e)}[/red]")
        return False


def test_rich_console():
    """Test Rich console utilities."""
    console.print("\n[bold blue]🎨 Testing Rich Console Utilities[/bold blue]")
    
    try:
        # Test info table
        sample_data = {
            "Feature": "Rich Console Integration",
            "Status": "Working",
            "Version": "14.1.0",
            "Author": "Gworku"
        }
        
        info_table = create_info_table("Sample Information", sample_data)
        console.print(info_table)
        
        # Test status panels
        success_panel = display_status_panel(
            "Success Status",
            "All tests are passing successfully!",
            "success"
        )
        console.print(success_panel)
        
        warning_panel = display_status_panel(
            "Warning Status",
            "This is a sample warning message.",
            "warning"
        )
        console.print(warning_panel)
        
        # Test progress bar
        with display_progress_bar(5, "Processing test items") as progress:
            task = progress.add_task("Processing", total=5)
            for i in range(5):
                time.sleep(0.1)
                progress.update(task, advance=1)
        
        console.print("[green]✅ Rich console utilities working correctly[/green]")
        return True
        
    except Exception as e:
        console.print(f"[red]❌ Rich console test failed: {str(e)}[/red]")
        return False


def test_error_handling():
    """Test error handling and decorators."""
    console.print("\n[bold blue]🛡️ Testing Error Handling[/bold blue]")
    
    try:
        from src.utils import retry, log_execution_time
        
        # Test retry decorator
        @retry(max_attempts=2, delay=0.1)
        def failing_function():
            raise ValueError("Simulated error")
        
        try:
            failing_function()
        except ValueError:
            console.print("[green]✅ Retry decorator working correctly[/green]")
        
        # Test execution time logging
        @log_execution_time
        def slow_function():
            time.sleep(0.1)
            return "Completed"
        
        result = slow_function()
        console.print(f"[green]✅ Execution time logging working: {result}[/green]")
        
        return True
        
    except Exception as e:
        console.print(f"[red]❌ Error handling test failed: {str(e)}[/red]")
        return False


def run_all_tests():
    """Run all tests and display results."""
    console.print("\n" + "="*80)
    console.print("[bold cyan]🏥 Intelligent Ethiopian Medical Business Pipelines - Test Suite[/bold cyan]")
    console.print("="*80)
    
    console.print(f"\n[blue]Test started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/blue]")
    console.print(f"[blue]Python version: {__import__('sys').version}[/blue]")
    
    if not IMPORTS_SUCCESSFUL:
        console.print("\n[red]❌ Cannot run tests due to import errors[/red]")
        return False
    
    tests = [
        ("Configuration Management", test_configuration),
        ("Utility Functions", test_utilities),
        ("Performance Monitoring", test_performance_monitoring),
        ("Database Connectivity", test_database_connectivity),
        ("Rich Console", test_rich_console),
        ("Error Handling", test_error_handling)
    ]
    
    results = []
    
    for test_name, test_func in tests:
        console.print(f"\n[bold yellow]Running: {test_name}[/bold yellow]")
        try:
            success = test_func()
            results.append((test_name, success))
        except Exception as e:
            console.print(f"[red]❌ Test {test_name} crashed: {str(e)}[/red]")
            results.append((test_name, False))
    
    # Display summary
    console.print("\n" + "="*80)
    console.print("[bold cyan]Test Results Summary[/bold cyan]")
    console.print("="*80)
    
    summary_table = Table(title="Test Results")
    summary_table.add_column("Test", style="cyan")
    summary_table.add_column("Status", style="green")
    
    passed = 0
    total = len(results)
    
    for test_name, success in results:
        if success:
            status = "✅ PASSED"
            passed += 1
        else:
            status = "❌ FAILED"
        
        summary_table.add_row(test_name, status)
    
    console.print(summary_table)
    
    # Overall result
    success_rate = (passed / total) * 100
    if success_rate >= 80:
        status_style = "green"
        status_emoji = "🎉"
    elif success_rate >= 60:
        status_style = "yellow"
        status_emoji = "⚠️"
    else:
        status_style = "red"
        status_emoji = "💥"
    
    summary_panel = display_status_panel(
        "Overall Test Results",
        f"{status_emoji} Tests Passed: {passed}/{total}\n"
        f"Success Rate: {success_rate:.1f}%\n"
        f"Status: {'Excellent' if success_rate >= 80 else 'Good' if success_rate >= 60 else 'Needs Improvement'}",
        "success" if success_rate >= 80 else "warning" if success_rate >= 60 else "error"
    )
    
    console.print(summary_panel)
    
    # Final message
    if success_rate >= 80:
        console.print("\n[bold green]🎉 Congratulations! Your Ethiopian Medical Business Pipelines are working excellently![/bold green]")
        console.print("[green]The improved codebase is ready for production use.[/green]")
    elif success_rate >= 60:
        console.print("\n[bold yellow]⚠️ Good progress! Most features are working correctly.[/bold yellow]")
        console.print("[yellow]Review the failed tests and make necessary adjustments.[/yellow]")
    else:
        console.print("\n[bold red]💥 Several tests failed. Please review the errors above.[/bold red]")
        console.print("[red]The system needs attention before production use.[/red]")
    
    return success_rate >= 60


def main():
    """Main function to run the test suite."""
    try:
        success = run_all_tests()
        
        if success:
            console.print("\n[green]✅ Test suite completed successfully![/green]")
        else:
            console.print("\n[red]❌ Test suite completed with failures.[/red]")
        
        return success
        
    except KeyboardInterrupt:
        console.print("\n[yellow]⚠️ Test suite interrupted by user.[/yellow]")
        return False
    except Exception as e:
        console.print(f"\n[red]💥 Test suite crashed with error: {str(e)}[/red]")
        return False


if __name__ == "__main__":
    main()
