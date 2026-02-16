#!/bin/bash

# Discord Bot Deployment Script
# This script helps you deploy updates to your Oracle Cloud server

# Configuration - UPDATE THESE VALUES
SERVER_IP="YOUR_PUBLIC_IP_HERE"
SSH_KEY="$HOME/.ssh/oracle-discord-bot.key"
SERVER_USER="ubuntu"
BOT_DIR="discord-bot"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}Discord Bot Deployment Script${NC}"
echo "================================"
echo ""

# Check if SSH key exists
if [ ! -f "$SSH_KEY" ]; then
    echo "❌ SSH key not found at: $SSH_KEY"
    echo "Please update the SSH_KEY variable in this script."
    exit 1
fi

# Check if SERVER_IP is set
if [ "$SERVER_IP" == "YOUR_PUBLIC_IP_HERE" ]; then
    echo "❌ Please update SERVER_IP in this script with your Oracle Cloud instance IP"
    exit 1
fi

echo -e "${GREEN}Step 1:${NC} Uploading files to server..."
scp -i "$SSH_KEY" -r \
    package.json \
    package-lock.json \
    index.js \
    .env \
    src/ \
    "$SERVER_USER@$SERVER_IP:~/$BOT_DIR/" 2>/dev/null

if [ $? -eq 0 ]; then
    echo "✅ Files uploaded successfully"
else
    echo "❌ Failed to upload files"
    exit 1
fi

echo ""
echo -e "${GREEN}Step 2:${NC} Installing dependencies and restarting bot..."
ssh -i "$SSH_KEY" "$SERVER_USER@$SERVER_IP" << 'ENDSSH'
cd ~/discord-bot
npm install --production
pm2 restart discord-bot || pm2 start index.js --name discord-bot
pm2 save
echo ""
echo "✅ Bot restarted successfully"
echo ""
echo "Recent logs:"
pm2 logs discord-bot --lines 20 --nostream
ENDSSH

echo ""
echo -e "${GREEN}Deployment complete!${NC}"
echo ""
echo "To view live logs, run:"
echo "  ssh -i $SSH_KEY $SERVER_USER@$SERVER_IP 'pm2 logs discord-bot'"
