color elflord
set ruler laststatus=2 number title hlsearch ts=3 sw=3
set incsearch ignorecase smartcase backspace=indent,eol,start

if has("autocmd")
	filetype plugin indent on
	" YAML (Ansible, yamllint) wants 2-space indents and no tabs
	autocmd FileType yaml setlocal ts=2 sw=2 sts=2 expandtab
endif
