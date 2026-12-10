-include .env
export

WEB_PORT ?= 8080
DEV_PORT ?= 5173

.PHONY: help install dev serve build preview test up down logs docker-build

help: ## Tampilkan daftar perintah
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(firstword $(MAKEFILE_LIST)) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

install: ## Pasang dependensi (npm ci)
	npm ci

dev: ## Vite + hot reload di host (http://localhost:<DEV_PORT, bawaan 5173>/ui/); /v1 diproksi ke DEV_API_UPSTREAM (backend Go)
	npm run dev

serve: install dev ## Tanpa Docker: npm ci + Vite (sama dengan dev, dependensi dipasang dulu)

build: ## Build produksi ke dist/
	npm run build

preview: build ## Pratinjau hasil build di host (tanpa nginx)
	npm run preview

test: ## Unit test (node --test)
	npm test

up: ## Build produksi + nginx di container (http://localhost:<WEB_PORT, bawaan 8080>/ui/); /v1 diproksi ke API_UPSTREAM (backend Go)
	docker compose up -d --build --wait

down: ## Hentikan container
	docker compose down

logs: ## Ikuti log nginx
	docker compose logs -f web

docker-build: ## Build image container saja
	docker build -t medvoice-web .
