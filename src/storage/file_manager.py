"""文件归档管理器"""
from __future__ import annotations

import json
import shutil
import yaml
from pathlib import Path
from datetime import datetime
from typing import Optional
from loguru import logger

from src.config import settings
from src.generator.style_corpus import build_revision_pairs


class FileManager:
    """本地文件归档管理"""

    def __init__(self):
        self.episodes_dir = settings.episodes_dir
        self.raw_dir = settings.raw_dir
        self.taste_dir = settings.taste_dir
        self.cache_dir = settings.cache_dir

    def _managed_roots(self) -> list[Path]:
        return [
            self.episodes_dir.resolve(strict=False),
            self.raw_dir.resolve(strict=False),
            self.taste_dir.resolve(strict=False),
            self.cache_dir.resolve(strict=False),
        ]

    def _resolve_managed_path(self, path: str | Path) -> Path:
        candidate = Path(path).expanduser().resolve(strict=False)
        roots = self._managed_roots()
        if not any(candidate == root or root in candidate.parents for root in roots):
            raise ValueError(f"拒绝操作非项目数据目录路径: {candidate}")
        return candidate

    def get_next_episode_number(self) -> int:
        """获取下一期编号"""
        existing = list(self.episodes_dir.glob("ep*"))
        if not existing:
            return 1
        numbers = []
        for d in existing:
            name = d.name
            if name.startswith("ep"):
                try:
                    num = int(name.split("_")[0].replace("ep", ""))
                    numbers.append(num)
                except:
                    continue
        return max(numbers) + 1 if numbers else 1

    def create_episode(self, title: str, source: str = "") -> Path:
        """创建新一期播客文件夹"""
        ep_num = self.get_next_episode_number()
        timestamp = datetime.now().strftime("%Y-%m")

        ep_dir = self.episodes_dir / f"ep{ep_num:03d}_{timestamp}"
        ep_dir.mkdir(parents=True, exist_ok=True)

        meta = {
            "number": ep_num,
            "title": title,
            "source": source,
            "created_at": datetime.now().isoformat(),
            "status": "draft",
        }

        with open(ep_dir / "_meta.yaml", "w", encoding="utf-8") as f:
            yaml.dump(meta, f, allow_unicode=True)

        logger.info(f"创建新一期播客: {ep_dir.name}")
        return ep_dir

    def save_ai_draft(self, episode_dir: Path, content: str):
        """保存AI初稿"""
        with open(episode_dir / "ai_draft.md", "w", encoding="utf-8") as f:
            f.write(content)

    def save_final_draft(self, episode_dir: Path, content: str):
        """保存最终定稿"""
        with open(episode_dir / "final_draft.md", "w", encoding="utf-8") as f:
            f.write(content)
        self.update_meta(episode_dir, status="final")

    def append_style_revisions(
        self,
        before: str,
        after: str,
        *,
        context: Optional[dict] = None,
    ) -> int:
        """Append user-approved sentence revisions to the private style corpus.

        The JSONL file lives under ``data/taste`` and is ignored by the public
        repository. Identical manuscripts produce no pairs and do not touch the
        file.
        """
        pairs = build_revision_pairs(before or "", after or "")
        if not pairs:
            return 0

        self.taste_dir.mkdir(parents=True, exist_ok=True)
        corpus_path = self.taste_dir / "style_revisions.jsonl"
        approved_at = datetime.now().isoformat()
        shared_context = {
            str(key): value
            for key, value in (context or {}).items()
            if value is not None
        }
        with open(corpus_path, "a", encoding="utf-8") as corpus_file:
            for pair in pairs:
                record = {
                    **pair,
                    "approved_at": approved_at,
                    **shared_context,
                }
                corpus_file.write(json.dumps(record, ensure_ascii=False) + "\n")
        return len(pairs)

    def load_style_revisions(self, limit: int = 200) -> list[dict]:
        """Load recent approved private revision pairs for exact reuse."""
        corpus_path = self.taste_dir / "style_revisions.jsonl"
        if not corpus_path.exists():
            return []
        records: list[dict] = []
        for line in corpus_path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict) and record.get("approved") is not False:
                records.append(record)
        return records[-max(1, min(int(limit or 1), 1000)):]

    def save_raw_data(self, episode_dir: Path, data: dict):
        """保存原始数据"""
        with open(episode_dir / "raw_data.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def save_social_post(self, episode_dir: Path, content: str):
        """保存社交媒体文案"""
        with open(episode_dir / "social_post.md", "w", encoding="utf-8") as f:
            f.write(content)

    def update_meta(self, episode_dir: Path, **kwargs):
        """更新元信息"""
        meta_file = episode_dir / "_meta.yaml"
        meta = {}
        if meta_file.exists():
            with open(meta_file, "r", encoding="utf-8") as f:
                meta = yaml.safe_load(f) or {}

        meta.update(kwargs)
        with open(meta_file, "w", encoding="utf-8") as f:
            yaml.dump(meta, f, allow_unicode=True)

    def list_episodes(self) -> list[dict]:
        """列出所有播客期数"""
        episodes = []
        for ep_dir in sorted(self.episodes_dir.glob("ep*")):
            if not ep_dir.is_dir():
                continue
            meta_file = ep_dir / "_meta.yaml"
            meta = {}
            if meta_file.exists():
                with open(meta_file, "r", encoding="utf-8") as f:
                    meta = yaml.safe_load(f) or {}

            # 检查文件状态
            files = list(ep_dir.glob("*"))
            has_ai_draft = (ep_dir / "ai_draft.md").exists()
            has_final = (ep_dir / "final_draft.md").exists()

            episodes.append({
                "path": str(ep_dir),
                "name": ep_dir.name,
                "number": meta.get("number", 0),
                "title": meta.get("title", "未命名"),
                "status": meta.get("status", "unknown"),
                "created_at": meta.get("created_at", ""),
                "has_ai_draft": has_ai_draft,
                "has_final": has_final,
                "files": [f.name for f in files],
            })
        return episodes

    def get_episode_content(self, episode_path: str, filename: str) -> Optional[str]:
        """读取期数特定文件内容"""
        path = Path(episode_path) / filename
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return None

    def save_taste_profile(self, profile: dict):
        """保存品味档案"""
        with open(self.taste_dir / "profile.json", "w", encoding="utf-8") as f:
            json.dump(profile, f, ensure_ascii=False, indent=2)

    def delete_managed_path(self, path: str | Path) -> bool:
        """Delete a recent app-created file or folder inside managed data dirs."""
        candidate = self._resolve_managed_path(path)
        if not candidate.exists():
            return False
        if candidate.is_dir():
            shutil.rmtree(candidate)
        else:
            candidate.unlink()
        return True

    def restore_managed_text_file(self, path: str | Path, previous_text: str | None, existed: bool) -> bool:
        """Restore a text file snapshot recorded before replacement."""
        candidate = self._resolve_managed_path(path)
        if not existed:
            if candidate.exists():
                return self.delete_managed_path(candidate)
            return False
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_text(previous_text or "", encoding="utf-8")
        return True

    def load_taste_profile(self) -> dict:
        """加载品味档案"""
        profile_file = self.taste_dir / "profile.json"
        if profile_file.exists():
            with open(profile_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def cache_data(self, key: str, data: dict, ttl: int = 3600):
        """缓存数据（简单实现）"""
        cache_file = self.cache_dir / f"{key}.json"
        cache_data = {
            "data": data,
            "cached_at": datetime.now().isoformat(),
        }
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(cache_data, f, ensure_ascii=False)


file_manager = FileManager()
