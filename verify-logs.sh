#!/bin/bash
# verify-logs.sh - Verify log structure and health

echo "=== Log Structure Verification ==="

LOG_DIR="./logs"

if [ ! -d "$LOG_DIR" ]; then
    echo "❌ Logs directory not found: $LOG_DIR"
    exit 1
fi

echo "✓ Base directory exists: $LOG_DIR"

# Check herosaga.log
if [ ! -e "$LOG_DIR/herosaga.log" ]; then
    echo "⚠️  herosaga.log does not exist yet (will be created on first run)"
    STRUCTURE="NOT_CREATED"
elif [ -f "$LOG_DIR/herosaga.log" ]; then
    echo "❌ herosaga.log is a FILE (old structure)"
    echo "   Run ./cleanup-old-logs.sh to convert"
    STRUCTURE="OLD"
elif [ -d "$LOG_DIR/herosaga.log" ]; then
    echo "✓ herosaga.log is a DIRECTORY (correct structure)"
    STRUCTURE="NEW"
fi

echo ""
echo "=== Structure Details ==="

if [ "$STRUCTURE" = "NEW" ] || [ "$STRUCTURE" = "NOT_CREATED" ]; then
    if [ -d "$LOG_DIR/herosaga.log" ]; then
        echo ""
        echo "Current log files in herosaga.log/:"
        file_count=$(ls -1 "$LOG_DIR/herosaga.log"/*.log 2>/dev/null | wc -l)
        
        if [ $file_count -eq 0 ]; then
            echo "  (empty - logs will be created when app starts)"
        else
            echo "  Total files: $file_count"
            ls -lh "$LOG_DIR/herosaga.log"/*.log 2>/dev/null | awk '{printf "  %-40s %8s\n", $9, $5}'
        fi
    fi
    
    echo ""
    echo "Archives:"
    archive_count=$(ls -1 "$LOG_DIR"/herosaga.log.*.tar.gz 2>/dev/null | wc -l)
    if [ $archive_count -eq 0 ]; then
        echo "  (none yet - will be created at midnight)"
    else
        echo "  Total archives: $archive_count"
        ls -lht "$LOG_DIR"/herosaga.log.*.tar.gz | head -5 | awk '{printf "  %-50s %8s  %s %s %s\n", $9, $5, $6, $7, $8}'
    fi
fi

echo ""
echo "=== Expected Structure ==="
echo "Correct:"
echo "  logs/"
echo "  ├── herosaga.log/                    <- DIRECTORY"
echo "  │   ├── routers_spin.log"
echo "  │   ├── routers_leaderboard.log"
echo "  │   └── ..."
echo "  ├── herosaga.log.2025-11-01.tar.gz"
echo "  └── herosaga.log.2025-10-31.tar.gz"
echo ""
echo "Incorrect:"
echo "  logs/"
echo "  └── herosaga.log                     <- FILE (old)"

echo ""
echo "=== Health Status ==="

if [ "$STRUCTURE" = "NEW" ]; then
    echo "✅ PASS - Structure is correct"
    exit 0
elif [ "$STRUCTURE" = "NOT_CREATED" ]; then
    echo "⚠️  PENDING - Will be created on first run"
    exit 0
elif [ "$STRUCTURE" = "OLD" ]; then
    echo "❌ FAIL - Old structure detected"
    echo ""
    echo "To fix, run: ./cleanup-old-logs.sh"
    exit 1
else
    echo "❓ UNKNOWN - Unable to determine structure"
    exit 1
fi