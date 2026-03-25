#!/usr/bin/env python3
"""
Add performance monitoring and latency tracking to voice bot
"""

import time
import logging
from functools import wraps
from typing import Dict, Any

# Performance logger
perf_logger = logging.getLogger('performance')

def track_performance(stage_name: str):
    """Decorator to track performance of functions"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                end_time = time.time()
                latency = (end_time - start_time) * 1000  # Convert to milliseconds
                
                perf_logger.info(f"[PERF] {stage_name}: {latency:.2f}ms - SUCCESS")
                
                # Add performance metadata to result if it's a tuple
                if isinstance(result, tuple) and len(result) >= 2:
                    answer, confidence = result[0], result[1]
                    if isinstance(result, tuple) and len(result) >= 3:
                        is_answered = result[2]
                        return (answer, confidence, is_answered, {
                            'latency_ms': latency,
                            'stage': stage_name,
                            'status': 'success'
                        })
                    else:
                        return (answer, confidence, {
                            'latency_ms': latency,
                            'stage': stage_name,
                            'status': 'success'
                        })
                
                return result
                
            except Exception as e:
                end_time = time.time()
                latency = (end_time - start_time) * 1000
                perf_logger.error(f"[PERF] {stage_name}: {latency:.2f}ms - ERROR: {e}")
                raise e
                
        return wrapper
    return decorator

class PerformanceTracker:
    def __init__(self):
        self.session_start = time.time()
        self.stages = {}
        
    def log_stage(self, stage_name: str, details: Dict[str, Any] = None):
        """Log a specific stage with timing"""
        current_time = time.time()
        elapsed = (current_time - self.session_start) * 1000
        
        self.stages[stage_name] = {
            'timestamp_ms': elapsed,
            'details': details or {}
        }
        
        perf_logger.info(f"[PERF] STAGE: {stage_name} at {elapsed:.2f}ms")
        
        if details:
            for key, value in details.items():
                perf_logger.info(f"[PERF] {stage_name}.{key}: {value}")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get performance summary"""
        total_time = (time.time() - self.session_start) * 1000
        
        return {
            'total_session_time_ms': total_time,
            'stages': self.stages,
            'stage_count': len(self.stages)
        }

# Global performance tracker
performance_tracker = PerformanceTracker()
