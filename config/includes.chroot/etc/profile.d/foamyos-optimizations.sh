#!/bin/bash
# FoamyOS shell performance tweaks (sourced by /etc/profile).
# All settings are cheap: no command is run at interactive login unless the
# tool is present, and nothing here blocks the prompt.

# Only touch interactive shells.
case $- in
    *i*) ;;
    *) return 0 2>/dev/null || exit 0 ;;
esac

# --- History: fewer writes, no duplicate/space-prefixed entries ---------------
HISTSIZE=10000
HISTFILESIZE=20000
HISTCONTROL=ignoreboth
HISTIGNORE='ls:ll:la:cd:pwd:exit:clear:history'
shopt -s histappend cmdhist lithist 2>/dev/null || true
shopt -s checkwinsize 2>/dev/null || true
shopt -s cdspell direxpand 2>/dev/null || true

# Do not check for new mail (saves a stat on every prompt).
MAILCHECK=

# --- Pager / editor defaults -------------------------------------------------
export PAGER="${PAGER:-less}"
export LESS="${LESS:--R -F -X -i -M}"
export EDITOR="${EDITOR:-nvim}"
export VISUAL="${VISUAL:-$EDITOR}"

# --- Colourised file listing -------------------------------------------------
if command -v dircolors >/dev/null 2>&1; then
    if [ -r ~/.dircolors ]; then
        eval "$(dircolors -b ~/.dircolors)"
    else
        eval "$(dircolors -b)"
    fi
fi

# `ls` must always work, with colours and file-type suffixes.
alias ls='ls -F --color=auto'
alias ll='ls -lah --color=auto'
alias la='ls -A --color=auto'
alias l='ls -CF --color=auto'
alias grep='grep --color=auto'
alias egrep='grep -E --color=auto'
alias fgrep='grep -F --color=auto'

# Quick navigation.
alias ..='cd ..'
alias ...='cd ../..'
alias ....='cd ../../..'
alias cd..='cd ..'

# A short, fast prompt (Starship/Fish provide the fancy one in their shells).
if [ "$(id -u)" -eq 0 ]; then
    PS1='\[\e[1;31m\][\u@\h \W]#\[\e[0m\] '
else
    PS1='\[\e[1;32m\][\u@\h \W]\$\[\e[0m\] '
fi

# Enable programmable completion if it has not been loaded yet.
if ! shopt -oq posix; then
    if [ -f /usr/share/bash-completion/bash_completion ]; then
        . /usr/share/bash-completion/bash_completion
    elif [ -f /etc/bash_completion ]; then
        . /etc/bash_completion
    fi
fi

# Optional modern tools: only initialised when installed, and never at the
# cost of a slow prompt.
command -v zoxide >/dev/null 2>&1 && eval "$(zoxide init bash --cmd cd 2>/dev/null)" || true
command -v direnv >/dev/null 2>&1 && eval "$(direnv hook bash 2>/dev/null)" || true

return 0 2>/dev/null || exit 0
