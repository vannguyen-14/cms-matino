#!/bin/bash
# cleanup-old-logs.sh - Chuyển đổi từ log file cũ sang folder structure mới

echo "=== Cleanup Old Log Structure ==="

LOG_DIR="./logs"

if [ ! -d "$LOG_DIR" ]; then
    echo "No logs directory found. Nothing to clean up."
    exit 0
fi

cd "$LOG_DIR"

# Kiểm tra xem herosaga.log có phải là file không
if [ -f "herosaga.log" ]; then
    echo "Found herosaga.log as FILE (old structure)"
    echo "Converting to directory structure..."
    
    # Backup file cũ
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    BACKUP_NAME="herosaga.log.backup.$TIMESTAMP"
    
    echo "Backing up to: $BACKUP_NAME"
    mv herosaga.log "$BACKUP_NAME"
    
    echo "Creating herosaga.log directory..."
    mkdir -p herosaga.log
    
    echo "✓ Conversion complete!"
    echo ""
    echo "Old log backed up to: $LOG_DIR/$BACKUP_NAME"
    echo "New structure ready at: $LOG_DIR/herosaga.log/"
    
elif [ -d "herosaga.log" ]; then
    echo "herosaga.log is already a DIRECTORY (new structure)"
    echo "No conversion needed."
    
else
    echo "herosaga.log does not exist yet."
    echo "Will be created automatically on first run."
fi

echo ""
echo "=== Cleanup Old Rotated Files ==="

# Backup các file .log cũ nếu có (không phải trong folder)
OLD_LOG_COUNT=$(ls -1 *.log 2>/dev/null | wc -l)
if [ $OLD_LOG_COUNT -gt 0 ]; then
    echo "Found $OLD_LOG_COUNT old log files in root:"
    ls -lh *.log
    
    echo ""
    read -p "Move these to old_logs/ directory? (y/n): " confirm
    
    if [ "$confirm" = "y" ]; then
        mkdir -p old_logs
        mv *.log old_logs/ 2>/dev/null
        echo "✓ Moved old logs to: $LOG_DIR/old_logs/"
    fi
fi

# Backup các file rotation cũ (.log.YYYY-MM-DD)
OLD_ROTATION_COUNT=$(ls -1 herosaga.log.20* 2>/dev/null | grep -v ".tar.gz$" | wc -l)
if [ $OLD_ROTATION_COUNT -gt 0 ]; then
    echo ""
    echo "Found $OLD_ROTATION_COUNT old rotation files:"
    ls -lh herosaga.log.20* 2>/dev/null | grep -v ".tar.gz$"
    
    echo ""
    read -p "Move these to old_rotations/ directory? (y/n): " confirm
    
    if [ "$confirm" = "y" ]; then
        mkdir -p old_rotations
        mv herosaga.log.20* old_rotations/ 2>/dev/null
        echo "✓ Moved old rotations to: $LOG_DIR/old_rotations/"
    fi
fi

cd ..

echo ""
echo "=== Current Structure ==="
ls -lh ./logs/

echo ""
echo "✓ Cleanup complete! You can now start the container."
echo "  Run: ./start.sh"