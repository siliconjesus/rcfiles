#!/bin/bash

# Personal scripts live here; _bashrc adds it to PATH when it exists.
mkdir -p ~/.local/bin

cp _bashrc ~/.bashrc
cp _vimrc ~/.vimrc
cp _conkyrc ~/.conkyrc
cp _inputrc ~/.inputrc
mkdir -p ~/.config/git
cp _gitconfig ~/.config/git/config
mkdir -p ~/.claude
cp _claude/settings.json ~/.claude/settings.json
cp _claude/statusline.sh ~/.claude/statusline.sh

# Stream Deck (StreamController flatpak), only if it's installed.
# Quit StreamController first or it may overwrite the page on exit.
SC=~/.var/app/com.core447.StreamController/data
if [ -d ~/.var/app/com.core447.StreamController ]; then
  mkdir -p "$SC/pages" "$SC/settings/decks" "$SC/plugins"
  sed "s|/home/siliconjesus|$HOME|g" _streamcontroller/pages/Default.json > "$SC/pages/Default.json"
  cp _streamcontroller/settings/decks/*.json "$SC/settings/decks/"
  cp -r _streamcontroller/plugins/. "$SC/plugins/"
fi
. ~/.bashrc
