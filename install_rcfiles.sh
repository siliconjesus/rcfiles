#!/bin/bash

# Personal scripts live here; _bashrc adds it to PATH when it exists.
mkdir -p ~/.local/bin

cp _bashrc ~/.bashrc
cp _vimrc ~/.vimrc
cp _conkyrc ~/.conkyrc
cp _inputrc ~/.inputrc
mkdir -p ~/.config/git
cp _gitconfig ~/.config/git/config
. ~/.bashrc
