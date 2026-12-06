#!/bin/bash
# FoamyOS su/sudo information display
# Shows system info when running su or sudo

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}FoamyOS 26.3 \"Owl\"${NC}"
echo ""

# Display tips based on command
case "$1" in
    su)
        echo -e "  ${YELLOW}Tip:${NC} Use 'su -' for a full login environment"
        echo -e "  ${YELLOW}Tip:${NC} Your password will not be echoed"
        echo -e "  ${YELLOW}Tip:${NC} You are switching to root user"
        ;;
    sudo)
        echo -e "  ${YELLOW}Tip:${NC} Use 'sudo -k' to kill your sudo timestamp"
        echo -e "  ${YELLOW}Tip:${NC} Use 'sudo -v' to update your timestamp"
        echo -e "  ${YELLOW}Tip:${NC} Commands are logged in /var/log/auth.log"
        ;;
esac

# Always show basic system info
echo -e "  ${GREEN}User:${NC} $(whoami)"
echo -e "  ${GREEN}Host:${NC} $(hostname)"
echo -e "  ${GREEN}Kernel:${NC} $(uname -r)"
echo -e "  ${GREEN}Uptime:${NC} $(uptime -p 2>/dev/null | sed 's/.*up //' | cut -d, -f1)"
echo ""
echo -e "${NC}========================================="