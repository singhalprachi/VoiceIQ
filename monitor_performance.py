#!/usr/bin/env python3
"""
Real-time performance monitoring terminal
"""

import subprocess
import time
import sys
import os

def monitor_performance_logs():
    print("🔍 Real-Time Voice Bot Performance Monitor")
    print("=" * 60)
    print("Press Ctrl+C to stop monitoring")
    print("=" * 60)
    
    # Check if log file exists
    log_file = "logs/app.log"
    if not os.path.exists(log_file):
        print(f"❌ Log file not found: {log_file}")
        print("💡 Make sure your voice bot is running and generating logs")
        return
    
    print(f"📊 Monitoring: {log_file}")
    print("🎯 Tracking [PERF] entries for latency analysis...")
    print("-" * 60)
    
    try:
        # Use tail-like behavior to follow logs
        process = subprocess.Popen(
            ['powershell', '-Command', f'Get-Content "{log_file}" -Wait -Tail 0'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            universal_newlines=True
        )
        
        perf_metrics = {
            'total_queries': 0,
            'avg_latency': 0,
            'max_latency': 0,
            'min_latency': float('inf'),
            'error_count': 0,
            'stages': {}
        }
        
        print("📈 Live Performance Metrics:")
        print("-" * 40)
        
        for line in iter(process.stdout.readline, ''):
            if '[PERF]' in line:
                print(f"🔍 {line.strip()}")
                
                # Extract performance data
                if 'embedding_search:' in line:
                    try:
                        latency = float(line.split('embedding_search:')[1].split('ms')[0])
                        perf_metrics['stages']['embedding'] = latency
                        perf_metrics['total_queries'] += 1
                        perf_metrics['avg_latency'] = (perf_metrics['avg_latency'] * (perf_metrics['total_queries'] - 1) + latency) / perf_metrics['total_queries']
                        perf_metrics['max_latency'] = max(perf_metrics['max_latency'], latency)
                        perf_metrics['min_latency'] = min(perf_metrics['min_latency'], latency)
                    except:
                        pass
                
                elif 'mini_llm_generation:' in line:
                    try:
                        latency = float(line.split('mini_llm_generation:')[1].split('ms')[0])
                        perf_metrics['stages']['llm'] = latency
                    except:
                        pass
                
                elif 'TTS generation:' in line:
                    try:
                        latency = float(line.split('TTS generation:')[1].split('ms')[0])
                        perf_metrics['stages']['tts'] = latency
                    except:
                        pass
                
                elif 'ERROR' in line:
                    perf_metrics['error_count'] += 1
                
                # Update display every 5 queries
                if perf_metrics['total_queries'] % 5 == 0:
                    display_metrics(perf_metrics)
        
        process.terminate()
        
    except KeyboardInterrupt:
        print(f"\n🛑 Monitoring stopped")
        display_metrics(perf_metrics)
        
    except Exception as e:
        print(f"❌ Error: {e}")

def display_metrics(metrics):
    """Display current performance metrics"""
    print(f"\n📊 Performance Summary:")
    print(f"   Total Queries: {metrics['total_queries']}")
    print(f"   Average Latency: {metrics['avg_latency']:.2f}ms")
    print(f"   Max Latency: {metrics['max_latency']:.2f}ms")
    print(f"   Min Latency: {metrics['min_latency']:.2f}ms")
    print(f"   Error Count: {metrics['error_count']}")
    
    if metrics['stages']:
        print(f"\n🎯 Stage Breakdown:")
        for stage, latency in metrics['stages'].items():
            print(f"   {stage}: {latency:.2f}ms")
    
    # Performance recommendations
    print(f"\n💡 Performance Analysis:")
    if metrics['avg_latency'] < 100:
        print("   ✅ Excellent performance!")
    elif metrics['avg_latency'] < 200:
        print("   ✅ Good performance")
    elif metrics['avg_latency'] < 500:
        print("   ⚠️ Moderate performance - consider optimization")
    else:
        print("   ❌ Poor performance - needs immediate attention")
    
    if metrics['error_count'] > 0:
        print(f"   ⚠️ {metrics['error_count']} errors detected - check logs")

if __name__ == "__main__":
    monitor_performance_logs()
