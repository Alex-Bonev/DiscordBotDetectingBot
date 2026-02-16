# Deployment Guide: Oracle Cloud Always Free Tier

This guide will walk you through deploying your Discord bot on Oracle Cloud's Always Free tier.

## Prerequisites

- Your Discord bot code ready to deploy
- A Discord bot token (in your `.env` file)
- An email address for Oracle Cloud account
- SSH client installed on your computer (built into macOS)

---

## Part 1: Create Oracle Cloud Account

### Step 1: Sign Up
1. Go to [cloud.oracle.com](https://cloud.oracle.com)
2. Click **"Sign up for Free"**
3. Fill out the form:
   - Select your **Home Region** (choose one closest to you - this CANNOT be changed later)
   - Provide email, phone number, etc.
4. **Important**: You'll need to provide a credit card for verification, but you won't be charged for Always Free resources
5. Complete the verification process

### Step 2: Verify Account
- Check your email for verification
- Complete phone verification
- Wait for account approval (usually immediate, can take up to 24 hours)

---

## Part 2: Create a VM Instance

### Step 1: Access Compute Dashboard
1. Log in to [cloud.oracle.com](https://cloud.oracle.com)
2. Click the **☰ hamburger menu** (top left)
3. Navigate to **Compute** → **Instances**
4. Click **"Create Instance"**

### Step 2: Configure Instance (Always Free)

**Basic Configuration:**
- **Name**: `discord-bot-server` (or any name you prefer)
- **Compartment**: Leave as default (root compartment)

**Placement:**
- **Availability Domain**: Leave as default

**Image and Shape:**
1. Click **"Change Image"**
   - Select **Ubuntu** (recommended: Ubuntu 22.04 or latest)
   - Click **"Select Image"**

2. Click **"Change Shape"**
   - Click **"Ampere"** or **"AMD"** (both are Always Free)
   - Select **VM.Standard.A1.Flex** (Ampere - ARM) or **VM.Standard.E2.1.Micro** (AMD)
   - **Recommended**: VM.Standard.E2.1.Micro (1/8 OCPU, 1GB RAM) - simpler compatibility
   - Click **"Select Shape"**

**Networking:**
- Leave default VCN and subnet
- **Assign a public IPv4 address**: ✅ Checked (IMPORTANT!)

**Add SSH Keys:**
1. **Select SSH key option**:
   - Choose **"Generate a key pair for me"** (easiest)
   - Click **"Save Private Key"** - downloads a `.key` file
   - Click **"Save Public Key"** - downloads a `.pub` file
   - **SAVE THESE FILES SECURELY** - you'll need them to access your server

   OR if you have your own SSH key:
   - Choose **"Upload public key files"**
   - Upload your `.pub` file

**Boot Volume:**
- Leave defaults (50GB is fine and Always Free)

### Step 3: Create the Instance
1. Review all settings
2. Click **"Create"**
3. Wait for the instance to provision (status changes from "Provisioning" to "Running")
4. **Note the Public IP address** - you'll need this!

---

## Part 3: Configure Firewall Rules

### Step 1: Update Security List
1. From your instance page, under **"Instance Details"**
2. Click on your **Subnet** link (under "Primary VNIC")
3. Click on your **Security List** link
4. Click **"Add Ingress Rules"**
5. Add the following rule:
   - **Source CIDR**: `0.0.0.0/0`
   - **IP Protocol**: `TCP`
   - **Destination Port Range**: `22`
   - **Description**: `SSH access`
6. Click **"Add Ingress Rules"**

*Note: Port 22 for SSH should already be there, but verify it exists*

---

## Part 4: Connect to Your Server

### Step 1: Prepare SSH Key (macOS/Linux)
```bash
# Move to your .ssh directory
mv ~/Downloads/ssh-key-*.key ~/.ssh/oracle-discord-bot.key

# Set correct permissions (REQUIRED)
chmod 400 ~/.ssh/oracle-discord-bot.key
```

### Step 2: Connect via SSH
```bash
# Replace YOUR_PUBLIC_IP with the IP from Oracle Cloud
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP
```

**First connection:**
- You'll see a warning about authenticity - type `yes`
- You should now be connected to your server!

---

## Part 5: Install Required Software

### Step 1: Update System
```bash
sudo apt update && sudo apt upgrade -y
```

### Step 2: Install Node.js (v20 LTS)
```bash
# Install Node.js 20.x
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs

# Verify installation
node --version  # Should show v20.x.x
npm --version
```

### Step 3: Install PM2 (Process Manager)
```bash
# Install PM2 globally
sudo npm install -g pm2

# Configure PM2 to start on boot
pm2 startup
# Copy and run the command it outputs
```

### Step 4: Install Git (if needed)
```bash
sudo apt install -y git
```

---

## Part 6: Deploy Your Discord Bot

### Step 1: Upload Your Bot Code

**Option A: Using Git (Recommended)**
```bash
# If your code is on GitHub
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
cd YOUR_REPO
```

**Option B: Using SCP (from your Mac)**
```bash
# From your local machine (new terminal)
cd "/Users/alexanderbonev/Desktop/Code Projects/DiscordBotDetectingBot"

# Upload to server
scp -i ~/.ssh/oracle-discord-bot.key -r . ubuntu@YOUR_PUBLIC_IP:~/discord-bot/
```

### Step 2: Set Up on Server
```bash
# Navigate to your bot directory
cd ~/discord-bot  # or ~/YOUR_REPO

# Install dependencies
npm install
```

### Step 3: Configure Environment Variables
```bash
# Create .env file
nano .env
```

Copy your environment variables (Discord token, API keys, etc.):
```
DISCORD_TOKEN=your_discord_token_here
LLM_API_KEY=your_llm_api_key_here
# Add other variables as needed
```

**Save and exit**: Press `Ctrl+X`, then `Y`, then `Enter`

### Step 4: Test the Bot
```bash
# Test run to make sure it works
node index.js  # or whatever your main file is

# If it works, press Ctrl+C to stop
```

---

## Part 7: Keep Bot Running 24/7 with PM2

### Step 1: Start with PM2
```bash
# Start your bot with PM2
pm2 start index.js --name discord-bot

# View status
pm2 status

# View logs
pm2 logs discord-bot
```

### Step 2: Save PM2 Configuration
```bash
# Save current PM2 process list
pm2 save

# PM2 will now restart your bot automatically if:
# - Server reboots
# - Bot crashes
# - Any other restart
```

### Useful PM2 Commands
```bash
pm2 status                    # View bot status
pm2 logs discord-bot          # View logs
pm2 restart discord-bot       # Restart bot
pm2 stop discord-bot          # Stop bot
pm2 delete discord-bot        # Remove from PM2
pm2 monit                     # Monitor CPU/memory usage
```

---

## Part 8: Updating Your Bot

When you make changes to your code:

### Option 1: Using Git
```bash
# SSH into your server
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP

# Navigate to bot directory
cd ~/discord-bot

# Pull latest changes
git pull

# Install any new dependencies
npm install

# Restart the bot
pm2 restart discord-bot
```

### Option 2: Using SCP
```bash
# From your local machine
cd "/Users/alexanderbonev/Desktop/Code Projects/DiscordBotDetectingBot"
scp -i ~/.ssh/oracle-discord-bot.key -r . ubuntu@YOUR_PUBLIC_IP:~/discord-bot/

# Then SSH in and restart
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP
cd ~/discord-bot
npm install
pm2 restart discord-bot
```

---

## Part 9: Monitoring & Maintenance

### Check Bot Status
```bash
# SSH into server
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP

# Check if bot is running
pm2 status

# View real-time logs
pm2 logs discord-bot --lines 100
```

### System Resources
```bash
# Check memory usage
free -h

# Check disk usage
df -h

# Monitor processes
htop  # Install with: sudo apt install htop
```

### Firewall Configuration (Optional)
```bash
# Enable UFW firewall
sudo ufw allow 22/tcp
sudo ufw enable
sudo ufw status
```

---

## Troubleshooting

### Bot Won't Start
```bash
# Check PM2 logs
pm2 logs discord-bot --err

# Test manually
node index.js
```

### Can't Connect via SSH
- Verify Security List allows port 22
- Check you're using correct IP address
- Verify SSH key permissions: `chmod 400 ~/.ssh/oracle-discord-bot.key`

### Out of Memory
- Oracle Free Tier gives 1GB RAM
- Monitor with `pm2 monit`
- Consider using AMD shape instead of Ampere if having issues

### Server Stopped
- Always Free instances should never stop unless you stop them
- Check Oracle Cloud dashboard for any notifications
- PM2 should auto-restart the bot if it crashes

---

## Security Best Practices

1. **Never commit `.env` to Git**
   - Add `.env` to `.gitignore`

2. **Keep system updated**
   ```bash
   sudo apt update && sudo apt upgrade -y
   ```

3. **Use SSH keys only** (disable password auth)
   ```bash
   sudo nano /etc/ssh/sshd_config
   # Set: PasswordAuthentication no
   sudo systemctl restart sshd
   ```

4. **Regular backups**
   - Export your `.env` file
   - Keep bot code in Git

---

## Cost Management

Oracle Cloud Always Free tier includes:
- ✅ 2 AMD Compute VMs (1/8 OCPU, 1GB RAM each)
- ✅ 4 Arm-based Ampere A1 cores (24GB RAM total)
- ✅ 200GB block storage
- ✅ 10TB outbound data transfer/month

**Your bot will stay FREE forever** as long as you:
- Use Always Free eligible shapes
- Don't exceed Always Free limits
- Don't manually upgrade to paid services

---

## Quick Reference

**SSH into server:**
```bash
ssh -i ~/.ssh/oracle-discord-bot.key ubuntu@YOUR_PUBLIC_IP
```

**Update bot:**
```bash
cd ~/discord-bot
git pull  # or upload new files
npm install
pm2 restart discord-bot
```

**View logs:**
```bash
pm2 logs discord-bot
```

**Check status:**
```bash
pm2 status
```

---

## Next Steps

1. ✅ Create Oracle Cloud account
2. ✅ Create VM instance
3. ✅ Configure security rules
4. ✅ Connect via SSH
5. ✅ Install Node.js and PM2
6. ✅ Deploy your bot
7. ✅ Start with PM2
8. 🎉 Your bot is now running 24/7!

For issues or questions, check the Oracle Cloud documentation or the troubleshooting section above.
