#!/bin/bash
# debug.sh - Debug script for daily folder rotation

echo "=== Container Status ==="
sudo docker ps -a | grep be-matino

echo ""
echo "=== Container Logs (last 30 lines) ==="
sudo docker logs --tail 30 be-matino

echo ""
echo "=== Container Resource Usage ==="
sudo docker stats be-matino --no-stream

echo ""
echo "=== Log Directory Structure ==="
echo "Base directory: ./logs/"
ls -lh ./logs/

echo ""
echo "=== Current Log Folder (herosaga.log/) ==="
if [ -d "./logs/herosaga.log" ]; then
    echo "Folder exists: YES"
    echo "Size: $(du -sh ./logs/herosaga.log | awk '{print $1}')"
    echo "Files:"
    ls -lh ./logs/herosaga.log/ | tail -n +2
    echo ""
    echo "File count: $(ls -1 ./logs/herosaga.log/*.log 2>/dev/null | wc -l)"
else
    echo "Current folder NOT FOUND!"
fi

echo ""
echo "=== Archived Logs ==="
archive_count=$(ls -1 ./logs/herosaga.log.*.tar.gz 2>/dev/null | wc -l)
echo "Archive count: $archive_count"
if [ $archive_count -gt 0 ]; then
    echo "Recent archives:"
    ls -lht ./logs/herosaga.log.*.tar.gz | head -5 | awk '{print "  " $9, "-", $5, "-", $6, $7, $8}'
fi

echo ""
echo "=== Log Health Check ==="
if [ -d "./logs/herosaga.log" ]; then
    for logfile in ./logs/herosaga.log/*.log; do
        if [ -f "$logfile" ]; then
            filename=$(basename "$logfile")
            size=$(ls -lh "$logfile" | awk '{print $5}')
            lines=$(wc -l < "$logfile" 2>/dev/null)
            last_modified=$(stat -c %y "$logfile" 2>/dev/null | cut -d'.' -f1)
            
            echo "[$filename]"
            echo "  Size: $size | Lines: $lines"
            echo "  Last modified: $last_modified"
        fi
    done
fi

echo ""
echo "=== Recent Errors ==="
if [ -d "./logs/herosaga.log" ]; then
    error_count=$(grep -c "ERROR" ./logs/herosaga.log/*.log 2>/dev/null | awk -F: '{sum+=$2} END {print sum}')
    echo "Total errors in current logs: $error_count"
    
    if [ $error_count -gt 0 ]; then
        echo "Recent errors (last 5):"
        grep "ERROR" ./logs/herosaga.log/*.log 2>/dev/null | tail -5
    fi
fi

echo ""
echo "=== Disk Usage ==="
echo "Total logs directory: $(du -sh ./logs | awk '{print $1}')"
echo "Current folder: $(du -sh ./logs/herosaga.log 2>/dev/null | awk '{print $1}')"
echo "Archives: $(du -ch ./logs/*.tar.gz 2>/dev/null | tail -1 | awk '{print $1}')"

echo ""
echo "=== Permissions Check ==="
ls -ld ./logs/
if [ -d "./logs/herosaga.log" ]; then
    ls -ld ./logs/herosaga.log/
fi

echo ""
echo "=== Inside Container Check ==="
echo "Container log directory:"
sudo docker exec be-matino ls -la /app/logs/ 2>/dev/null || echo "Cannot access container"

echo ""
echo "=== Rotation Status ==="
# Check if today's archive exists (means rotation happened)
today=$(date +%Y-%m-%d)
yesterday=$(date -d "yesterday" +%Y-%m-%d 2>/dev/null || date -v-1d +%Y-%m-%d 2>/dev/null)

if [ -f "./logs/herosaga.log.$yesterday.tar.gz" ]; then
    echo "Last rotation: Found archive for $yesterday"
    echo "Archive size: $(ls -lh ./logs/herosaga.log.$yesterday.tar.gz | awk '{print $5}')"
else
    echo "Last rotation: No recent archive found"
fi

echo ""
echo "=== Quick Commands ==="
echo "View logs:       ./view-logs.sh"
echo "Tail all logs:   tail -f ./logs/herosaga.log/*.log"
echo "Search errors:   grep -r ERROR ./logs/herosaga.log/"
echo "Manual rotate:   ./view-logs.sh (option 10)"