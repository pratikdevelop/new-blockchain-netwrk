#!/bin/bash
###############################################################################
# Green Giggle Network - Automated Installation Script
# Usage: curl -fsSL https://install.greengiggle.network | bash -s [bootstrap|node]
###############################################################################

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
INSTALL_DIR="/opt/blockchain"
DATA_DIR="/var/lib/blockchain"
LOG_DIR="/var/log/blockchain"
USER="blockchain"
PORT=5000
NODE_TYPE="${1:-node}"  # bootstrap or node

# Bootstrap nodes (update with your actual bootstrap nodes)
BOOTSTRAP_NODES=(
    "bootstrap.greengiggle.network:5000"
    "bootstrap2.greengiggle.network:5000"
)

###############################################################################
# Helper Functions
###############################################################################

print_header() {
    echo -e "${BLUE}"
    echo "╔═══════════════════════════════════════════════════════════════════╗"
    echo "║                                                                   ║"
    echo "║          Green Giggle Network - Installation Script              ║"
    echo "║                                                                   ║"
    echo "╚═══════════════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_root() {
    if [ "$EUID" -ne 0 ]; then
        log_error "Please run as root (use sudo)"
        exit 1
    fi
}

detect_os() {
    if [ -f /etc/os-release ]; then
        . /etc/os-release
        OS=$ID
        VERSION=$VERSION_ID
    else
        log_error "Cannot detect OS"
        exit 1
    fi
    
    log_info "Detected OS: $OS $VERSION"
}

###############################################################################
# Installation Functions
###############################################################################

install_dependencies() {
    log_info "Installing dependencies..."
    
    case $OS in
        ubuntu|debian)
            apt-get update
            apt-get install -y python3 python3-pip python3-venv git curl wget nginx certbot python3-certbot-nginx ufw
            ;;
        centos|rhel|fedora)
            yum install -y python3 python3-pip git curl wget nginx certbot python3-certbot-nginx firewalld
            ;;
        *)
            log_error "Unsupported OS: $OS"
            exit 1
            ;;
    esac
    
    log_info "✓ Dependencies installed"
}

install_python_packages() {
    log_info "Installing Python packages..."
    
    pip3 install --upgrade pip
    pip3 install flask flask-cors flask-socketio flask-limiter ecdsa requests psutil
    
    log_info "✓ Python packages installed"
}

create_user() {
    log_info "Creating blockchain user..."
    
    if id "$USER" &>/dev/null; then
        log_warn "User $USER already exists"
    else
        useradd -r -s /bin/false -d "$INSTALL_DIR" "$USER"
        log_info "✓ User created"
    fi
}

create_directories() {
    log_info "Creating directories..."
    
    mkdir -p "$INSTALL_DIR"
    mkdir -p "$DATA_DIR"
    mkdir -p "$LOG_DIR"
    
    chown -R "$USER:$USER" "$INSTALL_DIR" "$DATA_DIR" "$LOG_DIR"
    chmod 750 "$INSTALL_DIR" "$DATA_DIR" "$LOG_DIR"
    
    log_info "✓ Directories created"
}

download_blockchain() {
    log_info "Downloading blockchain code..."
    
    cd "$INSTALL_DIR"
    
    # In production, replace with actual repository
    cat > blockchain.py << 'EOF'
# Placeholder - Copy your actual blockchain.py content here
# Or download from repository:
# wget https://raw.githubusercontent.com/greengiggle/blockchain/main/blockchain.py
EOF
    
    cat > network_deployment.py << 'EOF'
# Placeholder - Copy your network_deployment.py content here
EOF
    
    chown "$USER:$USER" blockchain.py network_deployment.py
    chmod 644 blockchain.py network_deployment.py
    
    log_info "✓ Blockchain code downloaded"
}

configure_firewall() {
    log_info "Configuring firewall..."
    
    case $OS in
        ubuntu|debian)
            ufw --force enable
            ufw allow 22/tcp
            ufw allow 80/tcp
            ufw allow 443/tcp
            ufw allow $PORT/tcp
            ufw status
            ;;
        centos|rhel|fedora)
            systemctl start firewalld
            systemctl enable firewalld
            firewall-cmd --permanent --add-port=22/tcp
            firewall-cmd --permanent --add-port=80/tcp
            firewall-cmd --permanent --add-port=443/tcp
            firewall-cmd --permanent --add-port=$PORT/tcp
            firewall-cmd --reload
            ;;
    esac
    
    log_info "✓ Firewall configured"
}

create_systemd_service() {
    log_info "Creating systemd service..."
    
    local service_name="blockchain"
    local peers_arg=""
    
    if [ "$NODE_TYPE" = "bootstrap" ]; then
        service_name="blockchain-bootstrap"
        log_info "Creating BOOTSTRAP node service"
    else
        # Join bootstrap nodes
        for bootstrap in "${BOOTSTRAP_NODES[@]}"; do
            peers_arg="$peers_arg --peers $bootstrap"
        done
        log_info "Creating regular node service"
    fi
    
    cat > "/etc/systemd/system/${service_name}.service" <<EOF
[Unit]
Description=Green Giggle Blockchain Node
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$INSTALL_DIR
ExecStart=/usr/bin/python3 blockchain.py \\
    --port $PORT \\
    --host 0.0.0.0 \\
    --public \\
    $([ "$NODE_TYPE" = "bootstrap" ] && echo "--bootstrap") \\
    $peers_arg \\
    --difficulty 4 \\
    --db $DATA_DIR/blockchain.db \\
    --production
Restart=always
RestartSec=10
StandardOutput=append:$LOG_DIR/blockchain.log
StandardError=append:$LOG_DIR/blockchain-error.log

[Install]
WantedBy=multi-user.target
EOF
    
    systemctl daemon-reload
    systemctl enable "$service_name"
    
    log_info "✓ Systemd service created: $service_name"
}

configure_nginx() {
    log_info "Configuring Nginx..."
    
    # Get server's public IP or domain
    read -p "Enter your domain name (or press Enter to skip SSL): " DOMAIN
    
    if [ -z "$DOMAIN" ]; then
        log_warn "Skipping Nginx configuration (no domain provided)"
        return
    fi
    
    cat > "/etc/nginx/sites-available/blockchain" <<EOF
server {
    listen 80;
    server_name $DOMAIN;
    
    location / {
        proxy_pass http://localhost:$PORT;
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host \$host;
        proxy_cache_bypass \$http_upgrade;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        
        # Security headers
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-XSS-Protection "1; mode=block" always;
    }
    
    # Rate limiting
    limit_req_zone \$binary_remote_addr zone=blockchain_limit:10m rate=10r/s;
    limit_req zone=blockchain_limit burst=20 nodelay;
}
EOF
    
    # Enable site
    ln -sf /etc/nginx/sites-available/blockchain /etc/nginx/sites-enabled/
    rm -f /etc/nginx/sites-enabled/default
    
    # Test and restart nginx
    nginx -t && systemctl restart nginx
    
    # Setup SSL
    log_info "Setting up SSL certificate..."
    certbot --nginx -d "$DOMAIN" --non-interactive --agree-tos --register-unsafely-without-email || log_warn "SSL setup failed (manual setup may be needed)"
    
    log_info "✓ Nginx configured"
}

start_services() {
    log_info "Starting blockchain node..."
    
    local service_name="blockchain"
    [ "$NODE_TYPE" = "bootstrap" ] && service_name="blockchain-bootstrap"
    
    systemctl start "$service_name"
    sleep 5
    
    if systemctl is-active --quiet "$service_name"; then
        log_info "✓ Blockchain node started successfully"
    else
        log_error "Failed to start blockchain node"
        systemctl status "$service_name"
        exit 1
    fi
}

get_external_ip() {
    curl -s https://api.ipify.org || echo "unknown"
}

print_summary() {
    local external_ip=$(get_external_ip)
    
    echo ""
    echo -e "${GREEN}╔═══════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                                                                   ║${NC}"
    echo -e "${GREEN}║              Installation Complete! ✓                             ║${NC}"
    echo -e "${GREEN}║                                                                   ║${NC}"
    echo -e "${GREEN}╚═══════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    echo -e "${BLUE}Node Information:${NC}"
    echo -e "  Type:        ${YELLOW}$NODE_TYPE${NC}"
    echo -e "  External IP: ${YELLOW}$external_ip${NC}"
    echo -e "  Port:        ${YELLOW}$PORT${NC}"
    echo ""
    echo -e "${BLUE}Useful Commands:${NC}"
    echo -e "  Status:   ${YELLOW}sudo systemctl status blockchain${NC}"
    echo -e "  Logs:     ${YELLOW}sudo journalctl -u blockchain -f${NC}"
    echo -e "  Restart:  ${YELLOW}sudo systemctl restart blockchain${NC}"
    echo -e "  Stop:     ${YELLOW}sudo systemctl stop blockchain${NC}"
    echo ""
    echo -e "${BLUE}API Endpoints:${NC}"
    echo -e "  Health:   ${YELLOW}curl http://$external_ip:$PORT/health${NC}"
    echo -e "  Stats:    ${YELLOW}curl http://$external_ip:$PORT/stats${NC}"
    echo -e "  Peers:    ${YELLOW}curl http://$external_ip:$PORT/peers${NC}"
    echo ""
    
    if [ "$NODE_TYPE" = "bootstrap" ]; then
        echo -e "${GREEN}╔═══════════════════════════════════════════════════════════════════╗${NC}"
        echo -e "${GREEN}║  This is a BOOTSTRAP node - Other nodes can connect with:        ║${NC}"
        echo -e "${GREEN}║  --peers $external_ip:$PORT                                        ║${NC}"
        echo -e "${GREEN}╚═══════════════════════════════════════════════════════════════════╝${NC}"
        echo ""
    fi
    
    echo -e "${BLUE}Logs Location:${NC}"
    echo -e "  $LOG_DIR/blockchain.log"
    echo -e "  $LOG_DIR/blockchain-error.log"
    echo ""
    echo -e "${BLUE}Data Location:${NC}"
    echo -e "  $DATA_DIR/blockchain.db"
    echo ""
    echo -e "${GREEN}Next Steps:${NC}"
    echo -e "  1. Check node status: ${YELLOW}sudo systemctl status blockchain${NC}"
    echo -e "  2. Monitor logs: ${YELLOW}sudo journalctl -u blockchain -f${NC}"
    echo -e "  3. Test API: ${YELLOW}curl http://$external_ip:$PORT/stats${NC}"
    
    if [ "$NODE_TYPE" != "bootstrap" ]; then
        echo -e "  4. Check peers: ${YELLOW}curl http://localhost:$PORT/peers${NC}"
    fi
    
    echo ""
}

###############################################################################
# Main Installation Flow
###############################################################################

main() {
    print_header
    
    # Pre-flight checks
    check_root
    detect_os
    
    log_info "Installing Green Giggle Network ($NODE_TYPE node)..."
    echo ""
    
    # Installation steps
    install_dependencies
    install_python_packages
    create_user
    create_directories
    download_blockchain
    configure_firewall
    create_systemd_service
    
    # Optional: Nginx + SSL
    read -p "Configure Nginx reverse proxy? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        configure_nginx
    fi
    
    # Start services
    start_services
    
    # Print summary
    print_summary
}

###############################################################################
# Uninstall Function
###############################################################################

uninstall() {
    log_warn "Uninstalling Green Giggle Network..."
    
    # Stop services
    systemctl stop blockchain 2>/dev/null || true
    systemctl stop blockchain-bootstrap 2>/dev/null || true
    systemctl disable blockchain 2>/dev/null || true
    systemctl disable blockchain-bootstrap 2>/dev/null || true
    
    # Remove systemd services
    rm -f /etc/systemd/system/blockchain.service
    rm -f /etc/systemd/system/blockchain-bootstrap.service
    systemctl daemon-reload
    
    # Remove directories
    read -p "Remove blockchain data? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf "$DATA_DIR"
        log_info "Data removed"
    fi
    
    rm -rf "$INSTALL_DIR"
    rm -rf "$LOG_DIR"
    
    # Remove user
    userdel "$USER" 2>/dev/null || true
    
    # Remove nginx config
    rm -f /etc/nginx/sites-available/blockchain
    rm -f /etc/nginx/sites-enabled/blockchain
    systemctl reload nginx 2>/dev/null || true
    
    log_info "✓ Uninstall complete"
}

###############################################################################
# Script Entry Point
###############################################################################

# Check for uninstall flag
if [ "$1" = "uninstall" ]; then
    check_root
    uninstall
    exit 0
fi

# Run main installation
main

exit 0ch