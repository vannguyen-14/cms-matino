#!/bin/bash
# start.sh - Updated với auto cleanup cho folder structure mới

echo "=== Hero Saga Container Start ==="

# Tạo thư mục logs trên host nếu chưa có
mkdir -p ./logs

# Cleanup old log structure nếu cần
echo ""
echo "Checking log structure..."
if [ -f "./logs/herosaga.log" ]; then
    echo "⚠️  Found old log file structure"
    echo "Converting to directory structure..."
    
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    BACKUP_NAME="herosaga.log.backup.$TIMESTAMP"
    
    mv ./logs/herosaga.log "./logs/$BACKUP_NAME"
    echo "✓ Old log backed up to: ./logs/$BACKUP_NAME"
    
    mkdir -p ./logs/herosaga.log
    echo "✓ Created new directory structure"
fi

# Stop container nếu đang chạy
echo ""
echo "Stopping existing container..."
sudo docker stop cms-matino 2>/dev/null

# Xoá container
echo "Removing container..."
sudo docker rm cms-matino 2>/dev/null

# Xoá image
echo "Removing old image..."
sudo docker rmi cms-matino 2>/dev/null

# Dọn dẹp builder cache
echo "Cleaning build cache..."
sudo docker builder prune -f

# Build lại image không dùng cache
echo ""
echo "Building new image..."
sudo docker build --no-cache -t cms-matino .

if [ $? -ne 0 ]; then
    echo "❌ Build failed!"
    exit 1
fi

# Chạy container với volume mount cho logs
echo ""
echo "Starting container..."
sudo docker run -d \
  -p 8116:8116 \
  --network host \
  --name cms-matino \
  -v $(pwd)/logs:/app/logs \
  -e TZ=Asia/Yangon \
  -e PYTHONUNBUFFERED=1 \
  cms-matino

if [ $? -ne 0 ]; then
    echo "❌ Container start failed!"
    exit 1
fi

# Wait for container to start
echo ""
echo "Waiting for container to start..."
sleep 3

# Check container status
if sudo docker ps | grep -q cms-matino; then
    echo "✅ Container started successfully!"
    echo ""
    echo "Log structure: ./logs/herosaga.log/"
    echo "Archives will cms: ./logs/herosaga.log.YYYY-MM-DD.tar.gz"
    echo ""
    echo "Useful commands:"
    echo "  View logs:     ./view-logs.sh"
    echo "  Debug:         ./debug.sh"
    echo "  Container:     docker logs -f cms-matino"
    echo "  Real-time:     tail -f ./logs/herosaga.log/*.log"
else
    echo "❌ Container failed to start!"
    echo ""
    echo "Check logs with:"
    echo "  docker logs cms-matino"
    exit 1
fi