#!/bin/bash
# view-logs.sh - Viewer for daily folder rotation logs

echo "=== Hero Saga Daily Folder Logs ==="

if [ ! -d "./logs" ]; then
    echo "Logs directory not found."
    exit 1
fi

echo ""
echo "Current folder: ./logs/herosaga.log/"
if [ -d "./logs/herosaga.log" ]; then
    echo "Files in current folder:"
    ls -lh ./logs/herosaga.log/ | tail -n +2
else
    echo "No current log folder found!"
fi

echo ""
echo "Archived logs:"
ls -lh ./logs/herosaga.log.*.tar.gz 2>/dev/null | tail -5 || echo "No archives yet"

echo ""
echo "Choose option:"
echo "1. View Docker container logs"
echo "2. View current day log (specific module)"
echo "3. View real-time log (tail -f)"
echo "4. Extract and view archived log"
echo "5. Search in current logs"
echo "6. Search in archived logs"
echo "7. Log statistics"
echo "8. View all current logs"
echo "9. View errors in current logs"
echo "10. Manual rotation test"

read -p "Enter choice (1-10): " choice

case $choice in
    1)
        sudo docker logs -f be-matino
        ;;
    2)
        if [ ! -d "./logs/herosaga.log" ]; then
            echo "No current log folder"
            exit 1
        fi
        
        echo "Available modules:"
        ls -1 ./logs/herosaga.log/*.log 2>/dev/null | xargs -n 1 basename
        echo ""
        read -p "Enter module name (e.g., routers_spin.log): " module
        
        if [ -f "./logs/herosaga.log/$module" ]; then
            less "./logs/herosaga.log/$module"
        else
            echo "Module not found: $module"
        fi
        ;;
    3)
        if [ ! -d "./logs/herosaga.log" ]; then
            echo "No current log folder"
            exit 1
        fi
        
        echo "Available modules:"
        ls -1 ./logs/herosaga.log/*.log 2>/dev/null | xargs -n 1 basename
        echo ""
        read -p "Enter module name (or press Enter for all): " module
        
        if [ -z "$module" ]; then
            tail -f ./logs/herosaga.log/*.log
        elif [ -f "./logs/herosaga.log/$module" ]; then
            tail -f "./logs/herosaga.log/$module"
        else
            echo "Module not found"
        fi
        ;;
    4)
        echo "Available archives:"
        ls -1 ./logs/herosaga.log.*.tar.gz 2>/dev/null
        echo ""
        read -p "Enter archive name (e.g., herosaga.log.2025-11-01.tar.gz): " archive
        
        if [ ! -f "./logs/$archive" ]; then
            echo "Archive not found"
            exit 1
        fi
        
        # Extract to temp
        temp_dir="/tmp/herosaga_extract_$$"
        mkdir -p "$temp_dir"
        
        echo "Extracting $archive..."
        tar -xzf "./logs/$archive" -C "$temp_dir"
        
        # List files
        echo "Files in archive:"
        find "$temp_dir" -name "*.log" -type f
        echo ""
        read -p "Enter module log to view: " module
        
        log_file=$(find "$temp_dir" -name "$module" -type f)
        if [ -f "$log_file" ]; then
            less "$log_file"
        else
            echo "Module not found in archive"
        fi
        
        # Cleanup
        rm -rf "$temp_dir"
        ;;
    5)
        if [ ! -d "./logs/herosaga.log" ]; then
            echo "No current log folder"
            exit 1
        fi
        
        read -p "Enter search term: " term
        read -p "Search in specific module? (leave empty for all): " module
        
        if [ -z "$module" ]; then
            echo "Searching in all current logs..."
            grep -Hn "$term" ./logs/herosaga.log/*.log 2>/dev/null
        else
            echo "Searching in $module..."
            grep -Hn "$term" "./logs/herosaga.log/$module" 2>/dev/null
        fi
        ;;
    6)
        read -p "Enter search term: " term
        read -p "Enter date (YYYY-MM-DD) or leave empty for all archives: " date
        
        if [ -z "$date" ]; then
            archives=$(ls -1 ./logs/herosaga.log.*.tar.gz 2>/dev/null)
        else
            archives="./logs/herosaga.log.$date.tar.gz"
        fi
        
        temp_dir="/tmp/herosaga_search_$$"
        mkdir -p "$temp_dir"
        
        for archive in $archives; do
            if [ -f "$archive" ]; then
                echo "Searching in $archive..."
                tar -xzf "$archive" -C "$temp_dir"
                grep -Hn "$term" "$temp_dir"/**/*.log 2>/dev/null
                rm -rf "$temp_dir"/*
            fi
        done
        
        rm -rf "$temp_dir"
        ;;
    7)
        echo "=== LOG STATISTICS ==="
        echo "Base directory: $(pwd)/logs"
        echo ""
        
        if [ -d "./logs/herosaga.log" ]; then
            echo "CURRENT FOLDER (herosaga.log/):"
            current_size=$(du -sh ./logs/herosaga.log | awk '{print $1}')
            echo "  Total size: $current_size"
            echo "  Files:"
            
            for logfile in ./logs/herosaga.log/*.log; do
                if [ -f "$logfile" ]; then
                    filename=$(basename "$logfile")
                    size=$(ls -lh "$logfile" | awk '{print $5}')
                    lines=$(wc -l < "$logfile" 2>/dev/null || echo 0)
                    errors=$(grep -c "ERROR" "$logfile" 2>/dev/null || echo 0)
                    warnings=$(grep -c "WARNING" "$logfile" 2>/dev/null || echo 0)
                    
                    echo "    [$filename]"
                    echo "      Size: $size | Lines: $lines"
                    echo "      Errors: $errors | Warnings: $warnings"
                fi
            done
        fi
        
        echo ""
        echo "ARCHIVED LOGS:"
        archive_count=$(ls -1 ./logs/herosaga.log.*.tar.gz 2>/dev/null | wc -l)
        archive_size=$(du -sh ./logs/herosaga.log.*.tar.gz 2>/dev/null | awk '{sum+=$1} END {print sum}' || echo 0)
        echo "  Count: $archive_count archives"
        echo "  Total size: $(du -ch ./logs/herosaga.log.*.tar.gz 2>/dev/null | tail -1 | awk '{print $1}')"
        
        echo ""
        echo "Recent archives:"
        ls -lht ./logs/herosaga.log.*.tar.gz 2>/dev/null | head -5 | awk '{print "  " $9, "-", $5}'
        
        echo ""
        echo "TOTAL DISK USAGE:"
        du -sh ./logs
        ;;
    8)
        if [ -d "./logs/herosaga.log" ]; then
            echo "Viewing all current logs (last 20 lines each)..."
            for logfile in ./logs/herosaga.log/*.log; do
                if [ -f "$logfile" ]; then
                    echo ""
                    echo "=== $(basename $logfile) ==="
                    tail -20 "$logfile"
                fi
            done
        else
            echo "No current log folder"
        fi
        ;;
    9)
        if [ -d "./logs/herosaga.log" ]; then
            echo "=== ERRORS IN CURRENT LOGS ==="
            grep -H "ERROR" ./logs/herosaga.log/*.log 2>/dev/null | tail -50
        else
            echo "No current log folder"
        fi
        ;;
    10)
        echo "WARNING: This will trigger log rotation manually!"
        read -p "Are you sure? (yes/no): " confirm
        
        if [ "$confirm" = "yes" ]; then
            echo "Triggering manual rotation..."
            sudo docker exec be-matino python3 -c "from logging_config import rotate_and_compress; rotate_and_compress()"
            echo "Done! Check ./logs/ for new archive"
        fi
        ;;
    *)
        echo "Invalid choice"
        ;;
esac