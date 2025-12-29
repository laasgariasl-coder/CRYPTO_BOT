"""
Logger Utility Module
Provides centralized logging for the Crypto Analyzer Bot
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from typing import Optional, Dict, Any
import json
from datetime import datetime
import os


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging"""
    
    def format(self, record):
        log_record = {
            'timestamp': datetime.now().isoformat(),
            'level': record.levelname,
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
            'message': record.getMessage(),
        }
        
        # Add exception info if present
        if record.exc_info:
            log_record['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields if present
        if hasattr(record, 'extra'):
            log_record.update(record.extra)
        
        return json.dumps(log_record)


class ConsoleFormatter(logging.Formatter):
    """Custom formatter for console output with colors"""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',  # Cyan
        'INFO': '\033[32m',   # Green
        'WARNING': '\033[33m',  # Yellow
        'ERROR': '\033[31m',  # Red
        'CRITICAL': '\033[41m',  # Red background
        'RESET': '\033[0m',   # Reset
    }
    
    def format(self, record):
        # Format timestamp
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Get color for log level
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # Format message
        if record.levelname == 'INFO':
            prefix = f"[{timestamp}] ℹ️ "
        elif record.levelname == 'DEBUG':
            prefix = f"[{timestamp}] 🐛 "
        elif record.levelname == 'WARNING':
            prefix = f"[{timestamp}] ⚠️ "
        elif record.levelname == 'ERROR':
            prefix = f"[{timestamp}] ❌ "
        elif record.levelname == 'CRITICAL':
            prefix = f"[{timestamp}] 🚨 "
        else:
            prefix = f"[{timestamp}] "
        
        # Format the complete log message
        message = f"{color}{prefix}{record.getMessage()}{reset}"
        
        # Add module and line number for DEBUG level
        if record.levelname == 'DEBUG':
            message += f" ({record.module}:{record.lineno})"
        
        return message


def setup_logger(
    name: str = "CryptoAnalyzer",
    log_file: Optional[str] = None,
    level: str = "INFO",
    max_size: int = 10485760,  # 10MB
    backup_count: int = 5,
    console_output: bool = True,
    json_logging: bool = False
) -> logging.Logger:
    """
    Setup and configure a logger with file and console handlers
    
    Args:
        name: Logger name
        log_file: Path to log file
        level: Logging level
        max_size: Maximum size of log file before rotation
        backup_count: Number of backup files to keep
        console_output: Whether to output to console
        json_logging: Whether to use JSON format for file logging
    
    Returns:
        Configured logger instance
    """
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Create formatters
    if json_logging:
        file_formatter = JSONFormatter()
    else:
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    console_formatter = ConsoleFormatter()
    
    # File handler (if log_file is provided)
    if log_file:
        # Create logs directory if it doesn't exist
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)
        
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(getattr(logging, level.upper()))
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    # Console handler
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(getattr(logging, level.upper()))
        console_handler.setFormatter(console_formatter)
        logger.addHandler(console_handler)
    
    # Prevent propagation to root logger
    logger.propagate = False
    
    return logger


def get_logger(name: str = "CryptoAnalyzer") -> logging.Logger:
    """
    Get or create a logger instance
    
    Args:
        name: Logger name
    
    Returns:
        Logger instance
    """
    return logging.getLogger(name)


class PerformanceLogger:
    """Logger for performance metrics"""
    
    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.timers: Dict[str, float] = {}
    
    def start_timer(self, name: str):
        """Start a timer with given name"""
        self.timers[name] = datetime.now().timestamp()
        self.logger.debug(f"Timer '{name}' started")
    
    def stop_timer(self, name: str) -> float:
        """Stop timer and return elapsed time in seconds"""
        if name not in self.timers:
            self.logger.warning(f"Timer '{name}' not found")
            return 0.0
        
        elapsed = datetime.now().timestamp() - self.timers[name]
        self.logger.info(f"Timer '{name}' completed in {elapsed:.4f} seconds")
        del self.timers[name]
        return elapsed
    
    def log_metric(self, name: str, value: Any, level: str = "INFO"):
        """Log a performance metric"""
        log_method = getattr(self.logger, level.lower())
        log_method(f"Metric '{name}': {value}")


# Create default logger
default_logger = setup_logger()


if __name__ == "__main__":
    # Test the logger
    logger = setup_logger("TestLogger", "logs/test.log", "DEBUG")
    
    logger.debug("This is a debug message")
    logger.info("This is an info message")
    logger.warning("This is a warning message")
    logger.error("This is an error message")
    logger.critical("This is a critical message")
    
    # Test performance logger
    perf_logger = PerformanceLogger(logger)
    perf_logger.start_timer("test_operation")
    import time
    time.sleep(0.1)
    elapsed = perf_logger.stop_timer("test_operation")
    print(f"Elapsed time: {elapsed:.3f} seconds")