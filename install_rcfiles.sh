#!/bin/bash

cp _bashrc ~/.bashrc
cp _vimrc ~/.vimrc
cp _conkyrc ~/.conkyrc
mkdir -p ~/.config/git
cp _gitconfig ~/.config/git/config
. ~/.bashrc
