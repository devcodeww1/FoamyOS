# FoamyOS Fish Configuration
# FoamyOS shell with Starship prompt.

# Environment
set -gx STARSHIP_CONFIG ~/.config/starship.toml
set -gx FASTFETCH_CONFIG ~/.config/fastfetch/config.jsonc
set -gx BTOP_CONFIG ~/.config/btop/btop.conf
set -gx EDITOR nvim
set -gx VISUAL nvim
set -gx PAGER less

# Path additions
set -gx PATH $PATH ~/.local/bin

# Aliases
# lsd uses the vendored JetBrainsMono Nerd Font Mono, so every icon renders.
alias ls='lsd --icon=always --group-dirs=first'
alias ll='lsd -l --icon=always --group-dirs=first'
alias la='lsd -la --icon=always --group-dirs=first'
alias lt='lsd --tree --icon=always'
alias cat='batcat --style=auto'
alias grep='rg --color=auto'
alias find='fd'
alias top='btop'
alias htop='btop'
alias vim='nvim'
alias vi='nvim'
alias ..='cd ..'
alias ...='cd ../..'
alias ....='cd ../../..'
alias mkdir='mkdir -p'
alias df='df -h'
alias du='du -h'
alias free='free -h'
alias ps='ps auxf'
alias ports='ss -tulnp'
alias myip='curl -s ifconfig.me'
alias weather='curl -s wttr.in'
alias update='sudo apt update && sudo apt upgrade -y'
alias cleanup='sudo apt autoremove -y && sudo apt clean'

# Git aliases
alias g='git'
alias gs='git status'
alias ga='git add'
alias gc='git commit -m'
alias gp='git push'
alias gl='git pull'
alias gd='git diff'
alias gb='git branch'
alias gco='git checkout'
alias glog='git log --oneline --graph --decorate --all'

# Functions
function mkcd
    mkdir -p $argv[1]
    cd $argv[1]
end

function extract
    if test -f $argv[1]
        switch $argv[1]
            case '*.tar.bz2' '*.tbz2'
                tar xjf $argv[1]
            case '*.tar.gz' '*.tgz'
                tar xzf $argv[1]
            case '*.bz2'
                bunzip2 $argv[1]
            case '*.rar'
                unrar x $argv[1]
            case '*.gz'
                gunzip $argv[1]
            case '*.tar'
                tar xf $argv[1]
            case '*.zip'
                unzip $argv[1]
            case '*.Z'
                uncompress $argv[1]
            case '*.7z'
                7z x $argv[1]
            case '*'
                echo "'$argv[1]' cannot be extracted via extract()"
        end
    else
        echo "'$argv[1]' is not a valid file"
    end
end

# Starship prompt (only if installed)
if type -q starship
    starship init fish | source
end

# History settings
set -g fish_history_size 10000
set -g fish_history_duplicates delete

# Completion
set -g fish_complete_path $fish_complete_path ~/.config/fish/completions

# Key bindings
bind \cr 'fzf-history-widget'
bind \ct 'fzf-file-widget'
bind \cg 'fzf-cd-widget'

# Direnv hook (if installed)
if type -q direnv
    direnv hook fish | source
end

# Zoxide (smart cd)
if type -q zoxide
    zoxide init fish | source
end

# Atuin (shell history)
if type -q atuin
    atuin init fish | source
end

# Fastfetch banner on interactive login (shows the FoamyOS ASCII logo).
if status is-interactive; and command -q fastfetch
    fastfetch --config ~/.config/fastfetch/config.jsonc
end

# Keep Fish's own greeting quiet; fastfetch is the welcome banner.
function fish_greeting
end
