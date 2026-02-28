# GitHub Publish Guide

## 1. Initialize Git (if needed)

```bash
git init
git branch -M main
```

## 2. Commit Current State

```bash
git add .
git commit -m "chore: bootstrap hustnav build scaffolding and docs"
```

## 3. Create GitHub Repository
- Create an empty repository on GitHub (no README/license/gitignore templates).

## 4. Connect Remote and Push
Replace `<YOUR_REPO_URL>`:

```bash
git remote add origin <YOUR_REPO_URL>
git push -u origin main
```

## 5. Verify CI
- Open GitHub Actions and confirm workflow `ci` passes:
  - backend tests
  - web-app tests/build
  - admin-web tests/build
