#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Agente Inteligente de Organización y Anti-Duplicados para Anime Downloader Pro.
Incluye:
- Clasificador entrenado (Naive Bayes + Reglas Heurísticas + Diccionario de Alias de Franquicias)
- Detección difusa (Fuzzy Matching) para agrupar temporadas, películas y OVAs bajo una misma franquicia
- Huella digital rápida (Fast Partial SHA-256) para detectar archivos de video repetidos aunque cambien de nombre
- Memoria persistente (agent_memory.json) que aprende de las descargas y de la biblioteca del usuario
- Asistente interactivo de comandos en español para organizar, auditar y consultar la colección
"""

import os
import re
import sys
import json
import math
import time
import ctypes
import shutil
import hashlib
from difflib import SequenceMatcher
from collections import defaultdict

from anime_downloader.config import DEFAULT_DOWNLOADS_DIR, MEMORY_FILE
from anime_downloader.core import security as _sec
from anime_downloader.core.security import (
    ensure_safe_path,
    sanitize_filename_strict,
    validate_safe_directory,
)


# =============================================================================
# CONOCIMIENTO BASE PRE-ENTRENADO DEL AGENTE (FRANQUICIAS Y CORPUS DE ENTRENAMIENTO)
# =============================================================================

# Diccionario de sinónimos y títulos alternativos (Romaji <-> Inglés <-> Español)
PRETRAINED_FRANCHISE_ALIASES = {
    "shingeki no kyojin": "Shingeki no Kyojin",
    "attack on titan": "Shingeki no Kyojin",
    "ataque a los titanes": "Shingeki no Kyojin",
    "boku no hero academia": "Boku no Hero Academia",
    "my hero academia": "Boku no Hero Academia",
    "kimetsu no yaiba": "Kimetsu no Yaiba",
    "demon slayer": "Kimetsu no Yaiba",
    "guardianes de la noche": "Kimetsu no Yaiba",
    "ore dake level up na ken": "Solo Leveling",
    "solo leveling": "Solo Leveling",
    "jujutsu kaisen": "Jujutsu Kaisen",
    "sousou no frieren": "Sousou no Frieren",
    "frieren": "Sousou no Frieren",
    "kusuriya no hitorigoto": "Kusuriya no Hitorigoto",
    "los diarios de la boticaria": "Kusuriya no Hitorigoto",
    "the apothecary diaries": "Kusuriya no Hitorigoto",
    "tensei shitara slime datta ken": "Tensei shitara Slime Datta Ken",
    "that time i got reincarnated as a slime": "Tensei shitara Slime Datta Ken",
    "tensura": "Tensei shitara Slime Datta Ken",
    "tate no yuusha no nariagari": "Tate no Yuusha no Nariagari",
    "the rising of the shield hero": "Tate no Yuusha no Nariagari",
    "dungeon ni deai wo motomeru no wa machigatteiru darou ka": "DanMachi",
    "danmachi": "DanMachi",
    "is it wrong to try to pick up girls in a dungeon": "DanMachi",
    "kono subarashii sekai ni shukufuku wo": "KonoSuba",
    "konosuba": "KonoSuba",
    "re zero kara hajimeru isekai seikatsu": "Re Zero kara Hajimeru Isekai Seikatsu",
    "re zero": "Re Zero kara Hajimeru Isekai Seikatsu",
    "mushoku tensei": "Mushoku Tensei",
    "sword art online": "Sword Art Online",
    "sao": "Sword Art Online",
    "one punch man": "One Punch Man",
    "mob psycho 100": "Mob Psycho 100",
    "kaguya sama wa kokurasetai": "Kaguya-sama wa Kokurasetai",
    "kaguya sama love is war": "Kaguya-sama wa Kokurasetai",
    "spy x family": "Spy x Family",
    "chainsaw man": "Chainsaw Man",
    "dandadan": "Dandadan",
    "oshi no ko": "Oshi no Ko",
    "blue lock": "Blue Lock",
    "haikyuu": "Haikyuu",
    "black clover": "Black Clover",
    "naruto shippuuden": "Naruto",
    "naruto shippuden": "Naruto",
    "naruto": "Naruto",
    "bleach sennen kessen hen": "Bleach",
    "bleach": "Bleach",
    "dragon ball super": "Dragon Ball",
    "dragon ball z": "Dragon Ball",
    "dragon ball daima": "Dragon Ball",
    "dragon ball": "Dragon Ball",
    "one piece": "One Piece",
    "fairy tail": "Fairy Tail",
    "hunter x hunter": "Hunter x Hunter",
    "fullmetal alchemist brotherhood": "Fullmetal Alchemist",
    "fullmetal alchemist": "Fullmetal Alchemist",
    "tokyo ghoul": "Tokyo Ghoul",
    "tokyo revengers": "Tokyo Revengers",
    "overlord": "Overlord",
    "dr stone": "Dr. Stone",
    "vinland saga": "Vinland Saga",
    "nanatsu no taizai": "Nanatsu no Taizai",
    "the seven deadly sins": "Nanatsu no Taizai",
    "kobayashi san chi no maid dragon": "Kobayashi-san Chi no Maid Dragon",
    "miss kobayashis dragon maid": "Kobayashi-san Chi no Maid Dragon",
    "seishun buta yarou": "Seishun Buta Yarou",
    "rascal does not dream of bunny girl senpai": "Seishun Buta Yarou",
    "gotoubun no hanayome": "Gotoubun no Hanayome",
    "the quintessential quintuplets": "Gotoubun no Hanayome",
    "boku no kokoro no yabai yatsu": "Boku no Kokoro no Yabai Yatsu",
    "the dangers in my heart": "Boku no Kokoro no Yabai Yatsu",
}

# Género principal pre-entrenado por franquicia para organizar incluso en búsqueda individual
PRETRAINED_FRANCHISE_GENRES = {
    "Shingeki no Kyojin": "Acción",
    "Boku no Hero Academia": "Shounen",
    "Kimetsu no Yaiba": "Acción",
    "Solo Leveling": "Acción",
    "Jujutsu Kaisen": "Acción",
    "Sousou no Frieren": "Fantasía",
    "Kusuriya no Hitorigoto": "Misterio",
    "Tensei shitara Slime Datta Ken": "Magia / Isekai",
    "Tate no Yuusha no Nariagari": "Magia / Isekai",
    "DanMachi": "Fantasía",
    "KonoSuba": "Comedia",
    "Re Zero kara Hajimeru Isekai Seikatsu": "Magia / Isekai",
    "Mushoku Tensei": "Magia / Isekai",
    "Sword Art Online": "Acción",
    "One Punch Man": "Acción",
    "Mob Psycho 100": "Sobrenatural",
    "Kaguya-sama wa Kokurasetai": "Romance",
    "Spy x Family": "Comedia",
    "Chainsaw Man": "Acción",
    "Dandadan": "Sobrenatural",
    "Oshi no Ko": "Drama",
    "Blue Lock": "Deportes",
    "Haikyuu": "Deportes",
    "Black Clover": "Shounen",
    "Naruto": "Shounen",
    "Bleach": "Shounen",
    "Dragon Ball": "Shounen",
    "One Piece": "Aventuras",
    "Fairy Tail": "Aventuras",
    "Hunter x Hunter": "Aventuras",
    "Fullmetal Alchemist": "Aventuras",
    "Tokyo Ghoul": "Terror",
    "Tokyo Revengers": "Acción",
    "Overlord": "Magia / Isekai",
    "Dr. Stone": "Ciencia Ficción",
    "Vinland Saga": "Histórico",
    "Nanatsu no Taizai": "Fantasía",
    "Kobayashi-san Chi no Maid Dragon": "Comedia",
    "Seishun Buta Yarou": "Romance",
    "Gotoubun no Hanayome": "Romance",
    "Boku no Kokoro no Yabai Yatsu": "Romance",
}

KNOWN_GENRE_FOLDERS = {
    "accion": "Acción",
    "acción": "Acción",
    "artes marciales": "Artes Marciales",
    "aventura": "Aventuras",
    "aventuras": "Aventuras",
    "carreras": "Carreras",
    "ciencia ficcion": "Ciencia Ficción",
    "ciencia ficción": "Ciencia Ficción",
    "comedia": "Comedia",
    "demencia": "Demencia",
    "demonios": "Demonios",
    "deportes": "Deportes",
    "drama": "Drama",
    "ecchi": "Ecchi",
    "escolares": "Escolares",
    "espacial": "Espacial",
    "fantasia": "Fantasía",
    "fantasía": "Fantasía",
    "harem": "Harem",
    "historico": "Histórico",
    "histórico": "Histórico",
    "infantil": "Infantil",
    "isekai": "Magia / Isekai",
    "magia": "Magia / Isekai",
    "magia isekai": "Magia / Isekai",
    "josei": "Josei",
    "juegos": "Juegos",
    "mecha": "Mecha",
    "militar": "Militar",
    "misterio": "Misterio",
    "musica": "Música",
    "música": "Música",
    "parodia": "Parodia",
    "policia": "Policía",
    "policía": "Policía",
    "psicologico": "Psicológico",
    "psicológico": "Psicológico",
    "recuentos de la vida": "Recuentos de la vida",
    "romance": "Romance",
    "samurai": "Samurai",
    "seinen": "Seinen",
    "shoujo": "Shoujo",
    "shounen": "Shounen",
    "sobrenatural": "Sobrenatural",
    "superpoderes": "Superpoderes",
    "suspenso": "Suspenso",
    "terror": "Terror",
    "vampiros": "Vampiros",
    "yaoi": "Yaoi",
    "yuri": "Yuri",
    # Categorías multi-media (Internet Archive: Series, Cine, Caricaturas, Documentales, Educación)
    "series de tv": "Series de TV",
    "cine y peliculas": "Cine y Películas",
    "cine y películas": "Cine y Películas",
    "dibujos animados": "Dibujos Animados",
    "documentales": "Documentales",
    "cursos y educacion": "Cursos y Educación",
    "cursos y educación": "Cursos y Educación",
    "western": "Western",
    "cine noir misterio": "Cine Noir - Misterio",
    "espacio nasa": "Espacio (NASA)",
    "programacion": "Programación",
    "programación": "Programación",
}

# Corpus de entrenamiento supervisado para el clasificador Naive Bayes del Agente
# Etiquetas: "SERIES_MAIN", "SEASON_SEQUEL", "MOVIE", "OVA", "SPECIAL"
TRAINING_CORPUS = [
    # Películas
    ("shingeki no kyojin movie guren no yumiya pelicula", "MOVIE"),
    ("kimetsu no yaiba mugen ressha hen the movie", "MOVIE"),
    ("jujutsu kaisen 0 movie pelicula gekijouban", "MOVIE"),
    ("boku no hero academia futari no hero movie", "MOVIE"),
    ("boku no hero academia world heroes mission pelicula", "MOVIE"),
    ("sword art online ordinal scale movie", "MOVIE"),
    ("sword art online progressive hoshinaki yoru no aria movie", "MOVIE"),
    ("kono subarashii sekai ni shukufuku wo kurenai densetsu movie", "MOVIE"),
    ("goblin slayer goblins crown movie pelicula", "MOVIE"),
    ("seishun buta yarou wa yumemiru shoujo no yume wo minai movie", "MOVIE"),
    ("gotoubun no hanayome movie pelicula", "MOVIE"),
    ("spy x family code white movie", "MOVIE"),
    ("haikyuu gomi suteba no kessen movie", "MOVIE"),
    ("overlord sei oukoku hen movie", "MOVIE"),
    ("violet evergarden the movie gekijouban", "MOVIE"),
    # OVAs / ONAs
    ("shingeki no kyojin ilse no techou ova oad", "OVA"),
    ("shingeki no kyojin kuinaki sentaku ova", "OVA"),
    ("boku no hero academia sukue kyujo kunren ova", "OVA"),
    ("tensei shitara slime datta ken ova oad", "OVA"),
    ("kaguya sama wa kokurasetai ova", "OVA"),
    ("mushoku tensei eris no goblin toubatsu ova", "OVA"),
    ("tonikaku kawaii sora no mukou ova", "OVA"),
    ("horimiya piece ova", "OVA"),
    ("arifureta ova", "OVA"),
    ("highschool dxd ova", "OVA"),
    # Especiales
    ("shingeki no kyojin chimi kyara gekijou special especial", "SPECIAL"),
    ("one piece episode of east blue special especial", "SPECIAL"),
    ("kimetsu no yaiba hashira gouka kaigi especial", "SPECIAL"),
    ("re zero kara hajimeru break time special", "SPECIAL"),
    ("overlord ple ple pleiades special especial", "SPECIAL"),
    ("solo leveling recap special", "SPECIAL"),
    # Secuelas / Temporadas
    ("shingeki no kyojin season 2 segunda temporada", "SEASON_SEQUEL"),
    ("shingeki no kyojin season 3 part 2", "SEASON_SEQUEL"),
    ("shingeki no kyojin the final season part 2", "SEASON_SEQUEL"),
    ("boku no hero academia 2nd season", "SEASON_SEQUEL"),
    ("boku no hero academia 3rd season", "SEASON_SEQUEL"),
    ("boku no hero academia 4th season", "SEASON_SEQUEL"),
    ("boku no hero academia 5th season", "SEASON_SEQUEL"),
    ("boku no hero academia 6th season", "SEASON_SEQUEL"),
    ("boku no hero academia 7th season", "SEASON_SEQUEL"),
    ("overlord ii 2nd season", "SEASON_SEQUEL"),
    ("overlord iii 3rd season", "SEASON_SEQUEL"),
    ("overlord iv 4th season", "SEASON_SEQUEL"),
    ("kaguya sama wa kokurasetai ultra romantic 3rd season", "SEASON_SEQUEL"),
    ("mushoku tensei ii isekai ittara honki dasu 2nd season", "SEASON_SEQUEL"),
    ("tate no yuusha no nariagari season 2 season 3", "SEASON_SEQUEL"),
    ("jujutsu kaisen 2nd season", "SEASON_SEQUEL"),
    ("one punch man 2nd season", "SEASON_SEQUEL"),
    ("mob psycho 100 ii iii", "SEASON_SEQUEL"),
    ("dr stone new world season 3", "SEASON_SEQUEL"),
    ("vinland saga season 2", "SEASON_SEQUEL"),
    # Series principales (Temporada 1)
    ("shingeki no kyojin tv", "SERIES_MAIN"),
    ("boku no hero academia tv", "SERIES_MAIN"),
    ("kimetsu no yaiba tv", "SERIES_MAIN"),
    ("jujutsu kaisen tv", "SERIES_MAIN"),
    ("solo leveling tv", "SERIES_MAIN"),
    ("dandadan tv", "SERIES_MAIN"),
    ("chainsaw man tv", "SERIES_MAIN"),
    ("sousou no frieren tv", "SERIES_MAIN"),
    ("kusuriya no hitorigoto tv", "SERIES_MAIN"),
    ("overlord tv", "SERIES_MAIN"),
    ("spy x family tv", "SERIES_MAIN"),
    ("blue lock tv", "SERIES_MAIN"),
]

# Palabras de ruido que se eliminan al extraer la raíz de una franquicia
SUFFIX_NOISE_PATTERNS = [
    r"\b(?:the\s+)?final\s+season\b.*$",
    r"\b(?:season|temporada|temp|part|parte|cour)\s*\d+.*$",
    r"\b\d+(?:st|nd|rd|th)\s+season\b.*$",
    r"\b(?:segunda|tercera|cuarta|quinta|sexta|septima|séptima)\s+temporada\b.*$",
    r"\b(?:the\s+movie|movie|pelicula|película|gekijouban|film)\b.*$",
    r"\b(?:ova|oad|ona|special|especial|recap)\b.*$",
    r"\b(?:sub\s*espa[ñn]ol|latino|castellano|hd|1080p|720p)\b.*$",
    r"\s+s\d+(?:\s+.*)?$",
    r"\s+(?:ii|iii|iv|v|vi)(?:\s+.*)?$",
]

ROMAN_TO_INT = {
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
    "vi": 6,
    "vii": 7,
}

ORDINAL_WORDS_TO_INT = {
    "primera": 1,
    "segunda": 2,
    "tercera": 3,
    "cuarta": 4,
    "quinta": 5,
    "sexta": 6,
    "septima": 7,
    "séptima": 7,
}


class NaiveBayesAnimeClassifier:
    """
    Clasificador estadístico multinomial entrenado con suavizado de Laplace
    para categorizar títulos de anime y aprender de nuevos ejemplos del usuario.
    """

    def __init__(self):
        self.word_counts = defaultdict(lambda: defaultdict(int))
        self.class_counts = defaultdict(int)
        self.vocab = set()
        self.total_docs = 0

    @staticmethod
    def tokenize(text):
        cleaned = re.sub(r"[^a-zA-Z0-9áéíóúñÁÉÍÓÚÑ\s]", " ", text.lower())
        return [w for w in cleaned.split() if len(w) > 1]

    def fit(self, corpus):
        for text, label in corpus:
            self.train_one(text, label)

    def train_one(self, text, label):
        tokens = self.tokenize(text)
        if not tokens:
            return
        self.class_counts[label] += 1
        self.total_docs += 1
        for t in tokens:
            self.word_counts[label][t] += 1
            self.vocab.add(t)

    def predict(self, text):
        tokens = self.tokenize(text)
        if not tokens or self.total_docs == 0:
            return "SERIES_MAIN", 0.5

        vocab_size = max(1, len(self.vocab))
        best_label = "SERIES_MAIN"
        scores = {}

        for label, c_count in self.class_counts.items():
            log_prob = math.log(c_count / self.total_docs)
            total_words_in_class = sum(self.word_counts[label].values())
            for t in tokens:
                word_freq = self.word_counts[label].get(t, 0)
                log_prob += math.log((word_freq + 1) / (total_words_in_class + vocab_size))
            scores[label] = log_prob

        best_label = max(scores, key=scores.get)
        # Normalizar probabilidades con softmax para obtener nivel de confianza
        max_s = max(scores.values())
        exp_scores = {k: math.exp(v - max_s) for k, v in scores.items()}
        sum_exp = sum(exp_scores.values())
        confidence = exp_scores[best_label] / sum_exp if sum_exp > 0 else 0.5
        return best_label, round(confidence, 3)


class AnimeOrganizerAgent:
    """
    Agente Inteligente de Organización y Prevención de Duplicados.
    Mantiene memoria persistente, clasifica animes/episodios, evita descargas repetidas
    y reacomoda carpetas automáticamente.
    """

    def __init__(self, memory_path=None):
        self.memory_path = str(memory_path or MEMORY_FILE)

        # 1. Inicializar y entrenar el modelo clasificador
        self.classifier = NaiveBayesAnimeClassifier()
        self.classifier.fit(TRAINING_CORPUS)

        # 2. Estado de memoria persistente
        self.memory = {
            "version": 3,
            "user_config": self._default_user_config(),
            "watched_episodes": {},   # norm_fran -> {subfolder: [ep_nums]}
            "known_franchises": {},   # norm_key -> {canonical_name, genre, slugs: [], episodes: {subfolder: [eps]}}
            "custom_aliases": {},     # norm_alias -> canonical_name
            "file_hashes": {},        # fast_hash -> relative_path
            "storage_index": {},      # norm_storage_path -> {path, label, last_seen, franchises: {...}}
            "training_samples": [],   # [[text, label], ...]
            "stats": {
                "duplicates_prevented": 0,
                "files_organized": 0,
                "duplicates_removed": 0,
                "corrupt_removed": 0,
                "bytes_saved": 0,
                "last_scan": None
            }
        }
        self.load_memory()

    # =========================================================================
    # MEMORIA, CONFIGURACIÓN PERSISTENTE Y CONTROL DE CAPÍTULOS VISTOS
    # =========================================================================
    def load_memory(self):
        if os.path.exists(self.memory_path):
            try:
                with open(self.memory_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    for k in [
                        "user_config", "watched_episodes", "known_franchises",
                        "custom_aliases", "file_hashes", "storage_index",
                        "training_samples", "stats"
                    ]:
                        if k in data and isinstance(data[k], dict) and isinstance(self.memory.get(k), dict):
                            self.memory[k].update(data[k])
                        elif k in data:
                            self.memory[k] = data[k]
                # Re-entrenar con muestras aprendidas del usuario
                for sample in self.memory.get("training_samples", []):
                    if len(sample) == 2:
                        self.classifier.train_one(sample[0], sample[1])
            except Exception:
                pass

    @staticmethod
    def _default_user_config():
        return {
            "destination_dir": str(DEFAULT_DOWNLOADS_DIR),
            "parallel_downloads": 2,
            "all_seasons": True,
            "include_movies": True,
            "skip_existing": True,
            "theme": "Catppuccin Mocha",
            "custom_accent": None,
            "language": "es",
            "download_covers": True,
            "auto_check_missing": True,
            "separate_by_genre": True,
            "strict_mp4_security": True,
            "max_video_gb": 4,
            "min_free_disk_mb": 256,
            "linked_storage_dirs": [],
            "auto_switch_storage": True,
        }

    def get_user_config(self):
        defaults = self._default_user_config()
        cfg = self.memory.setdefault("user_config", defaults)
        for k, v in defaults.items():
            cfg.setdefault(k, v)
        return cfg

    def reset_user_config(self):
        self.memory["user_config"] = self._default_user_config()
        self.save_memory()
        return self.memory["user_config"]

    def clear_watched_history(self):
        self.memory["watched_episodes"] = {}
        self.save_memory()

    def update_user_config(self, **kwargs):
        cfg = self.get_user_config()
        cfg.update(kwargs)
        self.save_memory()

    def is_episode_watched(self, franchise_name, subfolder, ep_num):
        norm_f = self._clean_string(self.extract_canonical_franchise(franchise_name))
        watched_subs = self.memory.get("watched_episodes", {}).get(norm_f, {})
        return int(ep_num) in watched_subs.get(subfolder, [])

    def set_episode_watched(self, franchise_name, subfolder, ep_num, watched=True):
        norm_f = self._clean_string(self.extract_canonical_franchise(franchise_name))
        w_fran = self.memory.setdefault("watched_episodes", {}).setdefault(norm_f, {})
        w_list = w_fran.setdefault(subfolder, [])
        ep_int = int(ep_num)
        if watched and ep_int not in w_list:
            w_list.append(ep_int)
            w_list.sort()
        elif not watched and ep_int in w_list:
            w_list.remove(ep_int)
        self.save_memory()

    def save_memory(self):
        tmp_path = f"{self.memory_path}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.memory, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.memory_path)
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass

    def learn_sample(self, title_and_type, label):
        """Entrena al agente con un nuevo ejemplo confirmado y lo guarda en memoria."""
        self.classifier.train_one(title_and_type, label)
        pair = [title_and_type, label]
        if pair not in self.memory["training_samples"]:
            self.memory["training_samples"].append(pair)
            if len(self.memory["training_samples"]) > 500:
                self.memory["training_samples"].pop(0)
            self.save_memory()

    # =========================================================================
    # NORMALIZACIÓN Y EXTRACCIÓN DE FRANQUICIA CANÓNICA
    # =========================================================================
    @staticmethod
    def _clean_string(text):
        if not text:
            return ""
        s = text.lower()
        s = re.sub(r"\[.*?\]|\(.*?\)", " ", s)
        s = re.sub(r"[^a-z0-9áéíóúñ\s]", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    def extract_canonical_franchise(self, raw_title, dest_dir=None):
        """
        Determina el nombre canónico de la franquicia principal a partir de cualquier
        título de temporada, película, OVA o alias, evitando crear carpetas separadas
        para la misma serie.
        """
        if not raw_title:
            return "Anime"

        cleaned = self._clean_string(raw_title)

        # 1. Recortar sufijos de temporada / película / OVA
        base = cleaned
        for pattern in SUFFIX_NOISE_PATTERNS:
            base = re.sub(pattern, "", base, flags=re.IGNORECASE).strip()

        if not base:
            base = cleaned

        # 2. Revisar alias personalizados aprendidos y diccionario pre-entrenado
        for alias_dict in (self.memory.get("custom_aliases", {}), PRETRAINED_FRANCHISE_ALIASES):
            if base in alias_dict:
                return alias_dict[base]
            for alias_key, canonical_val in alias_dict.items():
                if base.startswith(alias_key + " ") or cleaned.startswith(alias_key + " "):
                    return canonical_val

        # 3. Comparación difusa (Fuzzy Matching) contra franquicias ya existentes en memoria o en disco
        existing_candidates = {}
        for norm_k, info in self.memory.get("known_franchises", {}).items():
            existing_candidates[norm_k] = info.get("canonical_name", norm_k.title())

        if dest_dir and os.path.exists(dest_dir):
            try:
                for entry in os.listdir(dest_dir):
                    full_p = os.path.join(dest_dir, entry)
                    if os.path.isdir(full_p):
                        norm_e = self._clean_string(entry)
                        if norm_e:
                            existing_candidates[norm_e] = entry
            except Exception:
                pass

        if base in existing_candidates:
            return existing_candidates[base]

        best_match_name = None
        best_score = 0.0
        for norm_existing, display_name in existing_candidates.items():
            # Si uno es prefijo exacto por palabras del otro (ej. "overlord" y "overlord iii")
            if base == norm_existing or base.startswith(norm_existing + " ") or norm_existing.startswith(base + " "):
                shorter = display_name if len(norm_existing) <= len(base) else self._format_clean_title(raw_title)
                return shorter

            ratio = SequenceMatcher(None, base, norm_existing).ratio()
            if ratio > best_score:
                best_score = ratio
                best_match_name = display_name

        if best_score >= 0.86 and best_match_name:
            return best_match_name

        return self._format_clean_title(raw_title)

    @staticmethod
    def _format_clean_title(raw_title):
        """Limpia un título dejando solo el nombre principal de la franquicia con buena capitalización."""
        t = re.sub(r"\[.*?\]", "", raw_title)
        for pattern in SUFFIX_NOISE_PATTERNS:
            t = re.sub(pattern, "", t, flags=re.IGNORECASE)
        t = re.sub(r"[:\-–—]+\s*$", "", t.strip())
        t = re.sub(r'[\\/*?:"<>|]', "", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t or "Anime"

    # =========================================================================
    # CLASIFICACIÓN INTELIGENTE DE SUBCARPETAS (TEMPORADAS, PELÍCULAS, OVAS)
    # =========================================================================
    def classify_subfolder(self, title, anime_type=""):
        """
        Usa reglas heurísticas + el clasificador Naive Bayes entrenado para
        asignar la subcarpeta exacta (Temporada 1, Temporada 2, Películas, OVAs, Especiales).
        """
        title_lower = (title or "").lower()
        type_lower = (anime_type or "").lower()
        combined = f"{title_lower} {type_lower}"

        # 1. Detección explícita de Películas / OVAs / Especiales por tipo o palabras clave fuertes
        if any(k in type_lower for k in ["película", "pelicula", "movie", "film"]) or any(
            k in title_lower for k in ["película", "pelicula", "the movie", " movie", "gekijouban", "mugen ressha"]
        ):
            self.learn_sample(combined, "MOVIE")
            return "Películas"

        if any(k in type_lower for k in ["ova", "oad", "ona"]) or any(
            k in title_lower for k in [" ova", " oad", "(ova)", " ona"]
        ):
            self.learn_sample(combined, "OVA")
            return "OVAs"

        if any(k in type_lower for k in ["especial", "special"]) or any(
            k in title_lower for k in [" special", " especial", "chimi kyara", "recap"]
        ):
            self.learn_sample(combined, "SPECIAL")
            return "Especiales"

        # 2. Detección de número de temporada explícito
        m_season = re.search(r"(?:season|temporada|temp|s)\s*0*(\d+)", title_lower)
        if m_season:
            s_num = int(m_season.group(1))
            m_part = re.search(r"(?:part|parte|cour)\s*0*(\d+)", title_lower)
            self.learn_sample(combined, "SEASON_SEQUEL" if s_num > 1 else "SERIES_MAIN")
            if m_part:
                return f"Temporada {s_num} - Parte {int(m_part.group(1))}"
            return f"Temporada {s_num}"

        m_ord = re.search(r"(\d+)(?:st|nd|rd|th)\s*season", title_lower)
        if m_ord:
            s_num = int(m_ord.group(1))
            self.learn_sample(combined, "SEASON_SEQUEL" if s_num > 1 else "SERIES_MAIN")
            return f"Temporada {s_num}"

        for word_ord, s_num in ORDINAL_WORDS_TO_INT.items():
            if f"{word_ord} temporada" in title_lower:
                return f"Temporada {s_num}"

        if "final season" in title_lower:
            m_part = re.search(r"(?:part|parte)\s*0*(\d+)", title_lower)
            if m_part:
                return f"Temporada Final - Parte {int(m_part.group(1))}"
            return "Temporada Final"

        # Números romanos al final del título (ej. "Overlord II", "Mob Psycho 100 III")
        cleaned_tokens = self._clean_string(title_lower).split()
        if len(cleaned_tokens) >= 2 and cleaned_tokens[-1] in ROMAN_TO_INT:
            s_num = ROMAN_TO_INT[cleaned_tokens[-1]]
            return f"Temporada {s_num}"

        # 3. Respaldo con el clasificador Naive Bayes entrenado
        pred_label, conf = self.classifier.predict(combined)
        if conf >= 0.72:
            if pred_label == "MOVIE":
                return "Películas"
            if pred_label == "OVA":
                return "OVAs"
            if pred_label == "SPECIAL":
                return "Especiales"

        return "Temporada 1"

    # =========================================================================
    # PREVENCIÓN DE DUPLICADOS (ANIMES Y EPISODIOS)
    # =========================================================================
    @staticmethod
    def compute_fast_file_hash(filepath):
        """
        Calcula una huella digital ultrarrápida (SHA-256 parcial + tamaño) leyendo
        los primeros 64KB, los 64KB centrales y los últimos 64KB del archivo MP4.
        Permite detectar videos idénticos en milisegundos sin leer cientos de MB completos.
        """
        try:
            size = os.path.getsize(filepath)
            if size <= 0:
                return None
            h = hashlib.sha256()
            h.update(str(size).encode("utf-8"))
            chunk_len = 65536
            with open(filepath, "rb") as f:
                h.update(f.read(chunk_len))
                if size > chunk_len * 2:
                    f.seek(size // 2)
                    h.update(f.read(chunk_len))
                if size > chunk_len:
                    f.seek(max(0, size - chunk_len))
                    h.update(f.read(chunk_len))
            return h.hexdigest()[:32]
        except Exception:
            return None

    @staticmethod
    def extract_episode_number_from_filename(filename):
        """Extrae el número de capítulo de un archivo MP4 con cualquier formato común."""
        name_no_ext = os.path.splitext(filename)[0]
        patterns = [
            r"(?:cap(?:itulo|ítulo)?|ep(?:isodio|isode)?|[-–])\s*0*(\d{1,4})\b",
            r"\b0*(\d{1,3})\s*\[sub",
            r"\bs\d+e0*(\d{1,3})\b",
        ]
        for pat in patterns:
            m = re.search(pat, name_no_ext, flags=re.IGNORECASE)
            if m:
                return int(m.group(1))
        return None

    def is_genre_folder_name(self, folder_name):
        """Indica si el nombre de una carpeta corresponde a una categoría de Género."""
        norm = self._clean_string(folder_name)
        return norm in KNOWN_GENRE_FOLDERS

    def normalize_genre_folder(self, raw_genre):
        """Normaliza el nombre del género para usar como carpeta limpia (ej. 'Magia / Isekai' -> 'Magia - Isekai')."""
        if not raw_genre:
            return "General"
        norm = self._clean_string(raw_genre)
        canonical_g = KNOWN_GENRE_FOLDERS.get(norm, raw_genre.strip())
        return re.sub(r'[\\/*?:"<>|]', "-", canonical_g).replace(" / ", " - ").strip()

    def detect_franchise_genre(self, franchise_name, hint_genre=None):
        """
        Determina el género de una franquicia usando:
        1. El género indicado explícitamente en la descarga/scraper
        2. La memoria aprendida por el Agente
        3. La base de conocimiento pre-entrenada del Agente
        """
        if hint_genre:
            return self.normalize_genre_folder(hint_genre)

        canonical = self.extract_canonical_franchise(franchise_name)
        norm_key = self._clean_string(canonical)

        # Revisar memoria aprendida
        fran_mem = self.memory.get("known_franchises", {}).get(norm_key, {})
        if fran_mem.get("genre"):
            return self.normalize_genre_folder(fran_mem["genre"])

        # Revisar diccionario pre-entrenado
        if canonical in PRETRAINED_FRANCHISE_GENRES:
            return self.normalize_genre_folder(PRETRAINED_FRANCHISE_GENRES[canonical])

        return "Anime General"

    def find_existing_franchise_location(self, title_or_slug, dest_dir):
        """
        Busca en TODA la carpeta de descargas (tanto en la raíz como dentro de cualquier
        carpeta de Género) si la franquicia ya existe, para no duplicar el mismo anime
        en dos géneros distintos.
        Retorna: (exists_bool, canonical_name, existing_folder_path, mp4_count)
        """
        canonical = self.extract_canonical_franchise(title_or_slug, dest_dir)
        norm_key = self._clean_string(canonical)

        if not dest_dir or not os.path.exists(dest_dir):
            return False, canonical, None, 0

        candidate_dirs = []
        try:
            for entry in os.listdir(dest_dir):
                full_p = os.path.join(dest_dir, entry)
                if not os.path.isdir(full_p):
                    continue
                if self.is_genre_folder_name(entry) or entry == "Anime General":
                    # Buscar dentro de la carpeta de Género
                    for sub_entry in os.listdir(full_p):
                        sub_full = os.path.join(full_p, sub_entry)
                        if os.path.isdir(sub_full):
                            candidate_dirs.append((sub_entry, sub_full))
                else:
                    candidate_dirs.append((entry, full_p))
        except Exception:
            pass

        for folder_title, folder_path in candidate_dirs:
            norm_folder = self._clean_string(folder_title)
            if norm_folder == norm_key or SequenceMatcher(None, norm_key, norm_folder).ratio() >= 0.88:
                mp4_count = sum(
                    1 for r, _, fs in os.walk(folder_path)
                    for f in fs if f.lower().endswith(".mp4") and os.path.getsize(os.path.join(r, f)) >= 512 * 1024
                )
                if mp4_count > 0:
                    return True, folder_title, folder_path, mp4_count

        return False, canonical, None, 0

    def resolve_franchise_directory(self, raw_title, dest_dir, genre_hint=None, separate_by_genre=True):
        """
        Devuelve la ruta de carpeta segura donde debe guardarse una franquicia:
        - Sanitiza contra traversal, Unicode RLO y nombres reservados de Windows.
        - Valida que la carpeta resultante quede estrictamente confinada dentro de `dest_dir`.
        - Si ya existe en otro género, reutiliza esa carpeta para NO duplicar el anime.
        """
        exists, canonical_name, existing_path, _ = self.find_existing_franchise_location(raw_title, dest_dir)
        safe_franchise = sanitize_filename_strict(canonical_name, fallback="Anime")

        if exists and existing_path:
            safe_existing = ensure_safe_path(dest_dir, existing_path)
            return safe_existing, canonical_name, os.path.basename(os.path.dirname(safe_existing))

        genre_folder = sanitize_filename_strict(
            self.detect_franchise_genre(canonical_name, hint_genre=genre_hint),
            fallback="Anime General",
        )
        if separate_by_genre:
            candidate_path = os.path.join(dest_dir, genre_folder, safe_franchise)
        else:
            candidate_path = os.path.join(dest_dir, safe_franchise)

        target_path = ensure_safe_path(dest_dir, candidate_path)
        os.makedirs(target_path, exist_ok=True)
        return target_path, canonical_name, genre_folder

    # =========================================================================
    # MULTI-ALMACENAMIENTO (MEMORIAS USB / DISCOS VINCULADOS SIN DUPLICADOS)
    # =========================================================================
    @staticmethod
    def _norm_storage_key(path):
        return os.path.normcase(os.path.normpath(os.path.abspath(str(path))))

    def get_linked_storage_dirs(self):
        cfg = self.get_user_config()
        raw_list = cfg.get("linked_storage_dirs") or []
        seen = set()
        result = []
        for p in raw_list:
            if not p:
                continue
            norm = self._norm_storage_key(p)
            if norm not in seen:
                seen.add(norm)
                result.append(os.path.abspath(str(p)))
        return result

    def get_all_storage_dirs(self, primary_dir=None):
        """Devuelve [destino_principal] + todos los dispositivos/carpetas vinculados sin repetir."""
        cfg_primary = primary_dir or self.get_user_config().get("destination_dir") or str(DEFAULT_DOWNLOADS_DIR)
        ordered = []
        seen = set()
        for p in [cfg_primary] + self.get_linked_storage_dirs():
            if not p:
                continue
            norm = self._norm_storage_key(p)
            if norm not in seen:
                seen.add(norm)
                ordered.append(os.path.abspath(str(p)))
        return ordered

    def add_linked_storage_dir(self, path, log_callback=None):
        """Valida, vincula e indexa una memoria USB, disco externo o carpeta adicional."""
        safe_path = validate_safe_directory(path)
        norm_new = self._norm_storage_key(safe_path)
        cfg = self.get_user_config()
        linked = list(cfg.get("linked_storage_dirs") or [])

        if all(self._norm_storage_key(p) != norm_new for p in linked):
            linked.append(safe_path)
            cfg["linked_storage_dirs"] = linked
            self.save_memory()

        if os.path.isdir(safe_path):
            self.index_storage_directory(safe_path, log_callback=log_callback)
        else:
            # Si la carpeta aún no existe en la unidad conectada, intentar crearla de forma segura
            parent_root = os.path.splitdrive(safe_path)[0]
            if parent_root and os.path.exists(parent_root + os.sep):
                os.makedirs(safe_path, exist_ok=True)
                self.index_storage_directory(safe_path, log_callback=log_callback)
        return safe_path

    def remove_linked_storage_dir(self, path, clear_index=True):
        """Desvincula un dispositivo o carpeta de almacenamiento."""
        norm_target = self._norm_storage_key(path)
        cfg = self.get_user_config()
        linked = [p for p in (cfg.get("linked_storage_dirs") or []) if self._norm_storage_key(p) != norm_target]
        cfg["linked_storage_dirs"] = linked
        if clear_index:
            self.memory.setdefault("storage_index", {}).pop(norm_target, None)
        self.save_memory()

    @staticmethod
    def detect_system_drives():
        """Detecta unidades conectadas (memorias USB, discos externos, discos locales) y su espacio libre."""
        drives = []
        if sys.platform == "win32":
            try:
                bitmask = ctypes.windll.kernel32.GetLogicalDrives()
                drive_type_names = {
                    2: "USB / Memoria",
                    3: "Disco Local",
                    4: "Unidad de Red",
                }
                for i in range(26):
                    if not (bitmask & (1 << i)):
                        continue
                    letter = chr(65 + i)
                    root = f"{letter}:\\"
                    dtype = ctypes.windll.kernel32.GetDriveTypeW(root)
                    if dtype not in drive_type_names:
                        continue
                    try:
                        usage = shutil.disk_usage(root)
                    except OSError:
                        continue
                    vol_buf = ctypes.create_unicode_buffer(261)
                    try:
                        ctypes.windll.kernel32.GetVolumeInformationW(
                            root, vol_buf, 261, None, None, None, None, 0
                        )
                        label = vol_buf.value.strip()
                    except Exception:
                        label = ""
                    drives.append({
                        "root": root,
                        "letter": f"{letter}:",
                        "label": label or drive_type_names[dtype],
                        "drive_type": drive_type_names[dtype],
                        "is_removable": (dtype == 2),
                        "free_gb": round(usage.free / (1024 ** 3), 2),
                        "total_gb": round(usage.total / (1024 ** 3), 2),
                    })
            except Exception:
                pass
        else:
            for base in ("/", "/media", "/mnt", "/Volumes"):
                if not os.path.isdir(base):
                    continue
                targets = [base] if base == "/" else [
                    os.path.join(base, e) for e in os.listdir(base)
                    if os.path.isdir(os.path.join(base, e))
                ]
                for t in targets:
                    try:
                        usage = shutil.disk_usage(t)
                        drives.append({
                            "root": t,
                            "letter": os.path.basename(t) or "/",
                            "label": os.path.basename(t) or "Root",
                            "drive_type": "USB / Memoria" if base != "/" else "Disco Local",
                            "is_removable": (base != "/"),
                            "free_gb": round(usage.free / (1024 ** 3), 2),
                            "total_gb": round(usage.total / (1024 ** 3), 2),
                        })
                    except OSError:
                        continue
        # Mostrar primero memorias USB / removibles y luego discos locales
        drives.sort(key=lambda d: (not d["is_removable"], d["root"]))
        return drives

    def index_storage_directory(self, storage_dir, log_callback=None):
        """
        Escanea una unidad/carpeta conectada y guarda su inventario en `storage_index`.
        Permite evitar descargas repetidas incluso cuando la memoria USB esté desconectada.
        """
        if not storage_dir or not os.path.isdir(storage_dir):
            return None
        inv = self._scan_single_storage_inventory(storage_dir)
        norm_key = self._norm_storage_key(storage_dir)
        drive_prefix = os.path.splitdrive(storage_dir)[0] or os.path.basename(storage_dir)

        franchises_snap = {}
        for a_info in inv["animes"]:
            canon = a_info["canonical_franchise"]
            f_norm = self._clean_string(canon)
            subs_snap = {
                sf_name: list(sf_data["episodes"])
                for sf_name, sf_data in a_info["subfolders"].items()
                if sf_data["episodes"]
            }
            franchises_snap[f_norm] = {
                "canonical_name": canon,
                "genre": a_info["genre"],
                "episode_count": a_info["episode_count"],
                "subfolders": subs_snap,
            }
            # Sincronizar también en known_franchises para el clasificador/recomendador
            kf = self.memory["known_franchises"].setdefault(
                f_norm, {"canonical_name": canon, "genre": a_info["genre"], "slugs": [], "episodes": {}}
            )
            if a_info["genre"] and not kf.get("genre"):
                kf["genre"] = a_info["genre"]
            for sf_name, ep_list in subs_snap.items():
                merged_eps = sorted(set(kf["episodes"].get(sf_name, [])) | set(ep_list))
                kf["episodes"][sf_name] = merged_eps

        self.memory.setdefault("storage_index", {})[norm_key] = {
            "path": os.path.abspath(storage_dir),
            "label": drive_prefix,
            "last_seen": time.strftime("%Y-%m-%d %H:%M:%S"),
            "franchises": franchises_snap,
        }
        self.save_memory()
        if log_callback:
            log_callback(
                f"💾 [Multi-Disco] Indexado '{storage_dir}': {inv['total_animes']} serie(s), {inv['total_episodes']} cap(s)."
            )
        return inv

    def index_all_linked_storages(self, primary_dir=None, log_callback=None):
        """Sincroniza el índice anti-duplicados de todos los dispositivos conectados."""
        all_dirs = self.get_all_storage_dirs(primary_dir)
        connected = 0
        offline = 0
        unique_franchises = set()
        total_eps = 0

        for s_dir in all_dirs:
            if os.path.isdir(s_dir):
                connected += 1
                self.index_storage_directory(s_dir, log_callback=log_callback)
            else:
                offline += 1

        idx_map = self.memory.get("storage_index", {})
        for s_dir in all_dirs:
            snap = idx_map.get(self._norm_storage_key(s_dir), {})
            for f_norm, f_data in snap.get("franchises", {}).items():
                unique_franchises.add(f_norm)
                total_eps += int(f_data.get("episode_count", 0))

        return {
            "connected": connected,
            "offline": offline,
            "total_devices": len(all_dirs),
            "total_franchises": len(unique_franchises),
            "total_episodes": total_eps,
        }

    def get_storage_devices_status(self, primary_dir=None):
        """Devuelve el estado completo (conectado/desconectado, GB libres, series indexadas) de cada dispositivo."""
        cfg_primary = primary_dir or self.get_user_config().get("destination_dir") or str(DEFAULT_DOWNLOADS_DIR)
        primary_norm = self._norm_storage_key(cfg_primary)
        idx_map = self.memory.get("storage_index", {})
        result = []

        for s_dir in self.get_all_storage_dirs(cfg_primary):
            norm = self._norm_storage_key(s_dir)
            connected = os.path.isdir(s_dir)
            free_gb = None
            total_gb = None
            if connected:
                try:
                    usage = shutil.disk_usage(s_dir)
                    free_gb = round(usage.free / (1024 ** 3), 2)
                    total_gb = round(usage.total / (1024 ** 3), 2)
                except OSError:
                    pass
            snap = idx_map.get(norm, {})
            frans = snap.get("franchises", {})
            ep_cnt = sum(int(fd.get("episode_count", 0)) for fd in frans.values())
            result.append({
                "path": s_dir,
                "is_primary": (norm == primary_norm),
                "connected": connected,
                "free_gb": free_gb,
                "total_gb": total_gb,
                "franchises_count": len(frans),
                "episodes_count": ep_cnt,
                "last_seen": snap.get("last_seen"),
            })
        return result

    def resolve_best_destination_dir(self, primary_dir, required_bytes=None):
        """
        Si el disco principal está desconectado o con poco espacio libre y `auto_switch_storage`
        está activado, selecciona automáticamente el dispositivo vinculado conectado con más espacio libre.
        Retorna: (chosen_dir, switched_bool)
        """
        min_bytes = int(required_bytes if required_bytes is not None else _sec.MIN_FREE_DISK_BYTES)

        def _free_space_of(path):
            probe = path
            while probe and not os.path.exists(probe):
                parent = os.path.dirname(probe)
                if parent == probe:
                    break
                probe = parent
            if not probe or not os.path.exists(probe):
                return -1
            try:
                return shutil.disk_usage(probe).free
            except OSError:
                return -1

        primary_free = _free_space_of(primary_dir)
        if primary_free >= min_bytes:
            return primary_dir, False

        cfg = self.get_user_config()
        if not cfg.get("auto_switch_storage", True):
            return primary_dir, False

        best_dir = None
        best_free = min_bytes - 1
        for cand in self.get_linked_storage_dirs():
            if self._norm_storage_key(cand) == self._norm_storage_key(primary_dir):
                continue
            if not os.path.isdir(cand):
                continue
            c_free = _free_space_of(cand)
            if c_free > best_free:
                best_free = c_free
                best_dir = cand

        if best_dir:
            return best_dir, True
        return primary_dir, False

    def find_existing_franchise_anywhere(self, title_or_slug, dest_dir):
        """
        Busca si una franquicia ya fue descargada en:
        1. La carpeta principal (`dest_dir`)
        2. Cualquier otra memoria/disco vinculado actualmente conectado
        3. El índice persistente (`storage_index`) de memorias/discos vinculados desconectados
        Retorna: (exists_bool, canonical_name, folder_path_or_none, ep_count, storage_root, is_online)
        """
        canonical = self.extract_canonical_franchise(title_or_slug, dest_dir)
        norm_key = self._clean_string(canonical)
        all_dirs = self.get_all_storage_dirs(dest_dir)

        # 1. Revisar en vivo todas las unidades conectadas (principal + vinculadas)
        for s_dir in all_dirs:
            if not os.path.isdir(s_dir):
                continue
            exists, f_title, f_path, mp4_cnt = self.find_existing_franchise_location(title_or_slug, s_dir)
            if exists:
                return True, f_title, f_path, mp4_cnt, s_dir, True

        # 2. Revisar el índice offline de memorias/discos vinculados que estén desconectados
        idx_map = self.memory.get("storage_index", {})
        allowed_keys = {self._norm_storage_key(d) for d in all_dirs}
        for s_key, snap in idx_map.items():
            if s_key not in allowed_keys:
                continue
            snap_path = snap.get("path", "")
            for f_norm, f_data in snap.get("franchises", {}).items():
                ep_cnt = int(f_data.get("episode_count", 0))
                if ep_cnt <= 0:
                    continue
                if f_norm == norm_key or SequenceMatcher(None, norm_key, f_norm).ratio() >= 0.88:
                    return True, f_data.get("canonical_name", canonical), None, ep_cnt, snap_path, False

        return False, canonical, None, 0, None, False

    def is_anime_already_downloaded(self, title_or_slug, dest_dir):
        """
        Verifica si una franquicia/serie ya existe con capítulos descargados en `dest_dir`
        o en cualquiera de las memorias/discos vinculados (conectados o desconectados).
        """
        exists, canonical_name, _, mp4_count, _, _ = self.find_existing_franchise_anywhere(title_or_slug, dest_dir)
        return exists, canonical_name, mp4_count

    def find_existing_episode_anywhere(self, franchise_name, subfolder, ep_num, save_folder, primary_dir=None):
        """
        Verifica si el capítulo `ep_num` de `franchise_name` ya existe en:
        1. La carpeta destino actual (`save_folder`)
        2. Cualquier otra memoria/disco vinculado conectado
        3. El índice persistente de memorias/discos vinculados desconectados
        Retorna: (found_bool, detail_label, storage_root, is_online)
        """
        # 1. Carpeta actual
        local_file = self.find_existing_episode_file(save_folder, ep_num)
        if local_file:
            return True, os.path.basename(local_file), primary_dir or save_folder, True

        canonical = self.extract_canonical_franchise(franchise_name)
        norm_fran = self._clean_string(canonical)
        norm_sub = self._clean_string(subfolder)
        all_dirs = self.get_all_storage_dirs(primary_dir)

        # 2. Otras unidades conectadas
        for s_dir in all_dirs:
            if not os.path.isdir(s_dir):
                continue
            exists, _, fran_path, _ = self.find_existing_franchise_location(canonical, s_dir)
            if not exists or not fran_path:
                continue
            cand_sub = os.path.join(fran_path, subfolder)
            if os.path.abspath(cand_sub) == os.path.abspath(save_folder):
                continue
            found = self.find_existing_episode_file(cand_sub, ep_num)
            if found:
                return True, os.path.basename(found), s_dir, True
            # Revisar subcarpetas con nombre equivalente (ej. Episodios vs Temporada 1)
            try:
                for entry in os.listdir(fran_path):
                    sub_full = os.path.join(fran_path, entry)
                    if os.path.isdir(sub_full) and self._clean_string(entry) == norm_sub:
                        found2 = self.find_existing_episode_file(sub_full, ep_num)
                        if found2:
                            return True, os.path.basename(found2), s_dir, True
            except OSError:
                pass

        # 3. Memorias/discos vinculados desconectados (índice persistente)
        idx_map = self.memory.get("storage_index", {})
        allowed_keys = {self._norm_storage_key(d) for d in all_dirs}
        for s_key, snap in idx_map.items():
            if s_key not in allowed_keys:
                continue
            snap_path = snap.get("path", "")
            if snap_path and os.path.isdir(snap_path):
                # Ya fue verificado en vivo arriba; si se borró manualmente, confiar en el disco conectado
                continue
            for f_norm, f_data in snap.get("franchises", {}).items():
                if f_norm == norm_fran or SequenceMatcher(None, norm_fran, f_norm).ratio() >= 0.88:
                    for sf_name, ep_list in f_data.get("subfolders", {}).items():
                        if self._clean_string(sf_name) == norm_sub and ep_num in ep_list:
                            return True, f"Cap {ep_num:02d} [Memoria desconectada]", snap_path, False

        return False, None, None, False

    def find_existing_episode_file(self, target_folder, ep_num):
        """
        Verifica si el capítulo `ep_num` ya existe y es un archivo MP4 íntegro dentro de `target_folder`
        aunque tenga un nombre ligeramente distinto, evitando descargas duplicadas.
        """
        if not os.path.exists(target_folder):
            return None

        try:
            from anime_downloader.core.downloader import verify_mp4_integrity
        except Exception:
            verify_mp4_integrity = lambda p: os.path.getsize(p) > 1024 * 1024

        try:
            for fname in os.listdir(target_folder):
                if not fname.lower().endswith(".mp4"):
                    continue
                fpath = os.path.join(target_folder, fname)
                if not verify_mp4_integrity(fpath):
                    continue
                detected_ep = self.extract_episode_number_from_filename(fname)
                if detected_ep == ep_num:
                    return fpath
        except Exception:
            pass
        return None

    def register_downloaded_episode(self, franchise_name, subfolder, ep_num, filepath, slug="", genre="", storage_root=None):
        """Registra un capítulo recién descargado, su género y su dispositivo en la memoria del agente."""
        norm_key = self._clean_string(franchise_name)
        if not norm_key:
            return

        fran_data = self.memory["known_franchises"].setdefault(
            norm_key,
            {"canonical_name": franchise_name, "genre": "", "slugs": [], "episodes": {}}
        )
        if genre:
            fran_data["genre"] = self.normalize_genre_folder(genre)
        elif not fran_data.get("genre"):
            fran_data["genre"] = self.detect_franchise_genre(franchise_name)

        if slug and slug not in fran_data["slugs"]:
            fran_data["slugs"].append(slug)

        ep_list = fran_data["episodes"].setdefault(subfolder, [])
        if ep_num not in ep_list:
            ep_list.append(ep_num)
            ep_list.sort()

        fhash = self.compute_fast_file_hash(filepath)
        if fhash:
            self.memory["file_hashes"][fhash] = filepath

        # Actualizar también el índice multi-dispositivo para proteger contra duplicados al desconectar USBs
        matched_root = storage_root
        if not matched_root and filepath:
            abs_fp = os.path.normcase(os.path.abspath(filepath))
            for cand_root in self.get_all_storage_dirs():
                norm_r = os.path.normcase(os.path.abspath(cand_root))
                if abs_fp.startswith(norm_r + os.sep) or abs_fp == norm_r:
                    matched_root = cand_root
                    break

        if matched_root:
            s_key = self._norm_storage_key(matched_root)
            idx_entry = self.memory.setdefault("storage_index", {}).setdefault(
                s_key,
                {
                    "path": os.path.abspath(matched_root),
                    "label": os.path.splitdrive(matched_root)[0] or os.path.basename(matched_root),
                    "last_seen": time.strftime("%Y-%m-%d %H:%M:%S"),
                    "franchises": {},
                },
            )
            idx_entry["last_seen"] = time.strftime("%Y-%m-%d %H:%M:%S")
            f_snap = idx_entry["franchises"].setdefault(
                norm_key,
                {
                    "canonical_name": franchise_name,
                    "genre": fran_data["genre"],
                    "episode_count": 0,
                    "subfolders": {},
                },
            )
            sf_eps = f_snap["subfolders"].setdefault(subfolder, [])
            if ep_num not in sf_eps:
                sf_eps.append(ep_num)
                sf_eps.sort()
            f_snap["episode_count"] = sum(len(v) for v in f_snap["subfolders"].values())

        self.save_memory()

    def record_duplicate_prevented(self):
        self.memory["stats"]["duplicates_prevented"] = self.memory["stats"].get("duplicates_prevented", 0) + 1
        self.save_memory()

    # =========================================================================
    # ESCANEO, AUTO-ACOMODO Y DEDUPLICACIÓN DE LA CARPETA DE DESCARGAS
    # =========================================================================
    def scan_and_organize_directory(self, dest_dir, dry_run=False, separate_by_genre=True, log_callback=None):
        """
        Escanea toda la carpeta de descargas y:
        1. Separa y agrupa las series en carpetas por Género: [Carpeta]/[Género]/[Franquicia]/[Temporada X | Películas | OVAs].
        2. Si una franquicia estaba dividida en varios géneros o carpetas sueltas, la unifica en una sola.
        3. Detecta y elimina archivos .mp4 repetidos (por mismo episodio o por huella digital SHA-256 idéntica).
        4. Limpia carpetas vacías y archivos .part corruptos de 0 bytes.
        """
        def _log(msg):
            if log_callback:
                log_callback(msg)

        report = {
            "files_moved": 0,
            "duplicates_removed": 0,
            "bytes_saved": 0,
            "folders_merged": 0,
            "total_franchises": 0,
            "total_episodes": 0,
            "actions": []
        }

        if not os.path.exists(dest_dir):
            os.makedirs(dest_dir, exist_ok=True)
            _log("🤖 [Agente] La carpeta de descargas está vacía y lista.")
            return report

        mode_str = "AUDITORÍA (Simulación)" if dry_run else "AUTO-ORGANIZACIÓN POR GÉNEROS Y LIMPIEZA"
        _log(f"🤖 [Agente] Iniciando {mode_str} en: {dest_dir}")

        # Paso 1: Recolectar todos los archivos .mp4 existentes
        all_mp4_files = []
        for root_d, _, files in os.walk(dest_dir):
            for f in files:
                full_p = os.path.join(root_d, f)
                if f.lower().endswith(".part"):
                    try:
                        if os.path.getsize(full_p) == 0 and not dry_run:
                            os.remove(full_p)
                    except Exception:
                        pass
                    continue
                if f.lower().endswith(".mp4"):
                    all_mp4_files.append(full_p)

        seen_hashes = {}            # fast_hash -> kept_filepath
        seen_episode_keys = {}      # (norm_franchise, subfolder, ep_num) -> (kept_filepath, size)
        franchise_assigned_genre = {}  # norm_franchise -> genre_folder

        for fpath in all_mp4_files:
            if not os.path.exists(fpath):
                continue

            fname = os.path.basename(fpath)
            fsize = os.path.getsize(fpath)
            rel_path = os.path.relpath(fpath, dest_dir)

            # 0. Verificar integridad del archivo MP4 (detectar videos corruptos o páginas HTML de error)
            try:
                from anime_downloader.core.downloader import verify_mp4_integrity
                is_valid_mp4 = verify_mp4_integrity(fpath)
            except Exception:
                is_valid_mp4 = (fsize > 512 * 1024)

            if not is_valid_mp4:
                action_msg = f"⚠️ Archivo corrupto/incompleto detectado y limpiado: '{rel_path}' ({fsize // 1024} KB)"
                report["actions"].append(action_msg)
                _log(f"   {action_msg}")
                report["duplicates_removed"] += 1
                report["bytes_saved"] += fsize
                if not dry_run:
                    try:
                        os.remove(fpath)
                    except Exception:
                        pass
                continue

            parts = rel_path.split(os.sep)

            # Detectar si el primer nivel ya es una carpeta de Género
            detected_genre_from_path = None
            if len(parts) >= 3 and (self.is_genre_folder_name(parts[0]) or parts[0] == "Anime General"):
                detected_genre_from_path = parts[0]
                raw_series_hint = parts[1]
                sub_hint = parts[2] if len(parts) > 3 else ""
            elif len(parts) >= 2 and (self.is_genre_folder_name(parts[0]) or parts[0] == "Anime General"):
                detected_genre_from_path = parts[0]
                raw_series_hint = re.split(r"\s*-\s*cap|\s+cap\s+", fname, flags=re.I)[0]
                sub_hint = ""
            else:
                raw_series_hint = parts[0] if len(parts) > 1 else re.split(r"\s*-\s*cap|\s+cap\s+", fname, flags=re.I)[0]
                sub_hint = parts[1] if len(parts) > 2 else ""

            canonical_franchise = self.extract_canonical_franchise(raw_series_hint, dest_dir)
            norm_fran = self._clean_string(canonical_franchise)

            # Asignar un único género consistente por franquicia para no dividirla en 2 géneros
            if norm_fran in franchise_assigned_genre:
                genre_folder = franchise_assigned_genre[norm_fran]
            else:
                genre_folder = self.detect_franchise_genre(canonical_franchise, hint_genre=detected_genre_from_path)
                franchise_assigned_genre[norm_fran] = genre_folder

            # Determinar subcarpeta ideal (Temporada X / Películas / OVAs)
            classify_input = f"{raw_series_hint} {sub_hint} {fname}"
            ideal_subfolder = self.classify_subfolder(classify_input)

            ep_num = self.extract_episode_number_from_filename(fname) or 1

            # 1A. Verificar duplicado exacto por huella binaria (SHA-256 rápido)
            fhash = self.compute_fast_file_hash(fpath)
            if fhash and fhash in seen_hashes:
                kept_file = seen_hashes[fhash]
                if os.path.abspath(kept_file) != os.path.abspath(fpath):
                    action_msg = f"🗑 Duplicado binario detectado: '{rel_path}' (idéntico a '{os.path.relpath(kept_file, dest_dir)}')"
                    report["actions"].append(action_msg)
                    _log(f"   {action_msg}")
                    report["duplicates_removed"] += 1
                    report["bytes_saved"] += fsize
                    if not dry_run:
                        try:
                            os.remove(fpath)
                        except Exception:
                            pass
                    continue
            elif fhash:
                seen_hashes[fhash] = fpath

            # 1B. Verificar duplicado lógico (misma franquicia, misma temporada y mismo número de capítulo)
            ep_key = (norm_fran, ideal_subfolder, ep_num)
            if ep_key in seen_episode_keys:
                prev_path, prev_size = seen_episode_keys[ep_key]
                if os.path.abspath(prev_path) != os.path.abspath(fpath):
                    if fsize > prev_size:
                        to_delete, to_keep, saved_b = prev_path, fpath, prev_size
                        seen_episode_keys[ep_key] = (fpath, fsize)
                    else:
                        to_delete, to_keep, saved_b = fpath, prev_path, fsize

                    action_msg = (
                        f"🗑 Capítulo repetido ({canonical_franchise} - {ideal_subfolder} Cap {ep_num:02d}): "
                        f"eliminando copia '{os.path.relpath(to_delete, dest_dir)}'"
                    )
                    report["actions"].append(action_msg)
                    _log(f"   {action_msg}")
                    report["duplicates_removed"] += 1
                    report["bytes_saved"] += saved_b
                    if not dry_run:
                        try:
                            os.remove(to_delete)
                        except Exception:
                            pass
                    if to_delete == fpath:
                        continue
            else:
                seen_episode_keys[ep_key] = (fpath, fsize)

            # Paso 2: Verificar si el archivo está en su carpeta de [Género]/[Franquicia]/[Temporada]
            if separate_by_genre:
                ideal_dir = os.path.join(dest_dir, genre_folder, canonical_franchise, ideal_subfolder)
                ideal_rel_display = f"{genre_folder}/{canonical_franchise}/{ideal_subfolder}/{fname}"
            else:
                ideal_dir = os.path.join(dest_dir, canonical_franchise, ideal_subfolder)
                ideal_rel_display = f"{canonical_franchise}/{ideal_subfolder}/{fname}"

            clean_series_title = canonical_franchise if ideal_subfolder == "Temporada 1" else f"{canonical_franchise} ({ideal_subfolder})"
            ideal_fname = f"{clean_series_title} - Cap {ep_num:02d} [Sub Español].mp4"
            ideal_path = os.path.join(ideal_dir, ideal_fname)

            current_dir = os.path.dirname(os.path.abspath(fpath))
            if os.path.normcase(current_dir) != os.path.normcase(os.path.abspath(ideal_dir)):
                action_msg = f"📂 Reubicando '{rel_path}' ➔ '{ideal_rel_display}'"
                report["actions"].append(action_msg)
                _log(f"   {action_msg}")
                report["files_moved"] += 1
                if not dry_run:
                    try:
                        os.makedirs(ideal_dir, exist_ok=True)
                        target_move_path = os.path.join(ideal_dir, fname)
                        if os.path.exists(target_move_path) and os.path.abspath(target_move_path) != os.path.abspath(fpath):
                            target_move_path = ideal_path
                        shutil.move(fpath, target_move_path)
                        fpath = target_move_path
                        seen_episode_keys[ep_key] = (fpath, fsize)
                        if fhash:
                            seen_hashes[fhash] = fpath
                    except Exception:
                        pass

            # Registrar en la memoria del agente
            if not dry_run and os.path.exists(fpath):
                self.register_downloaded_episode(canonical_franchise, ideal_subfolder, ep_num, fpath, genre=genre_folder)

        # Paso 3: Limpiar carpetas vacías que hayan quedado tras unificar franquicias
        if not dry_run:
            for root_d, dirs, _ in os.walk(dest_dir, topdown=False):
                for d in dirs:
                    dir_full = os.path.join(root_d, d)
                    try:
                        if not os.listdir(dir_full):
                            os.rmdir(dir_full)
                            report["folders_merged"] += 1
                    except Exception:
                        pass

        # Paso 4: Recalcular estadísticas globales de la biblioteca
        report["total_franchises"] = len(franchise_assigned_genre)
        report["total_episodes"] = len(seen_episode_keys)

        if not dry_run:
            self.memory["stats"]["files_organized"] = self.memory["stats"].get("files_organized", 0) + report["files_moved"]
            self.memory["stats"]["duplicates_removed"] = self.memory["stats"].get("duplicates_removed", 0) + report["duplicates_removed"]
            self.memory["stats"]["bytes_saved"] = self.memory["stats"].get("bytes_saved", 0) + report["bytes_saved"]
            self.memory["stats"]["last_scan"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self.save_memory()

        mb_saved = report["bytes_saved"] / (1024 * 1024)
        _log(
            f"✔ [Agente] Finalizado: {report['files_moved']} archivo(s) acomodados por género/temporada, "
            f"{report['duplicates_removed']} duplicado(s) eliminados ({mb_saved:.1f} MB liberados). "
            f"Biblioteca actual: {report['total_franchises']} serie(s), {report['total_episodes']} capítulo(s)."
        )
        return report

    # =========================================================================
    # INVENTARIO AL INICIO Y DETECCIÓN DE CAPÍTULOS PENDIENTES / INCOMPLETOS
    # =========================================================================
    def get_library_inventory(self, dest_dir, include_linked=False):
        """
        Escanea la carpeta de destino (y opcionalmente todos los dispositivos de almacenamiento
        vinculados que estén conectados) y devuelve el inventario unificado de series y episodios.
        """
        if not include_linked:
            return self._scan_single_storage_inventory(dest_dir)

        storage_dirs = [d for d in self.get_all_storage_dirs(dest_dir) if d and os.path.isdir(d)]
        if not storage_dirs:
            return {"total_animes": 0, "total_episodes": 0, "animes": []}
        if len(storage_dirs) == 1:
            return self._scan_single_storage_inventory(storage_dirs[0])

        merged_map = {}
        for s_dir in storage_dirs:
            single_inv = self._scan_single_storage_inventory(s_dir)
            drive_lbl = os.path.splitdrive(s_dir)[0] or os.path.basename(s_dir)
            for a_info in single_inv["animes"]:
                norm_fran = self._clean_string(a_info["canonical_franchise"])
                if norm_fran not in merged_map:
                    entry = dict(a_info)
                    entry["storage_roots"] = [drive_lbl]
                    entry["subfolders"] = {
                        sf: {
                            "path": d["path"],
                            "episodes": set(d["episodes"]),
                            "episode_files": dict(d["episode_files"]),
                            "sample_title": d["sample_title"],
                        }
                        for sf, d in a_info["subfolders"].items()
                    }
                    merged_map[norm_fran] = entry
                else:
                    entry = merged_map[norm_fran]
                    if drive_lbl not in entry["storage_roots"]:
                        entry["storage_roots"].append(drive_lbl)
                    for sf, d in a_info["subfolders"].items():
                        target_sf = entry["subfolders"].setdefault(sf, {
                            "path": d["path"],
                            "episodes": set(),
                            "episode_files": {},
                            "sample_title": d["sample_title"],
                        })
                        target_sf["episodes"].update(d["episodes"])
                        for ep_n, ep_p in d["episode_files"].items():
                            target_sf["episode_files"].setdefault(ep_n, ep_p)

        inventory = {"total_animes": 0, "total_episodes": 0, "animes": []}
        for _, f_entry in sorted(merged_map.items(), key=lambda x: x[1]["franchise"].lower()):
            total_f_eps = 0
            for sf_name, sf_data in f_entry["subfolders"].items():
                sorted_eps = sorted(sf_data["episodes"])
                sf_data["episodes"] = sorted_eps
                total_f_eps += len(sorted_eps)
            f_entry["episode_count"] = total_f_eps
            inventory["total_episodes"] += total_f_eps
            inventory["animes"].append(f_entry)
        inventory["total_animes"] = len(inventory["animes"])
        return inventory

    def _scan_single_storage_inventory(self, dest_dir):
        """
        Escanea rápidamente una carpeta de destino específica y devuelve el inventario exacto
        de series (franquicias), sus géneros, sus temporadas/subcarpetas y sus capítulos (.mp4).
        """
        inventory = {
            "total_animes": 0,
            "total_episodes": 0,
            "animes": []
        }
        if not dest_dir or not os.path.exists(dest_dir):
            return inventory

        franchise_map = {}  # norm_fran -> dict

        try:
            from anime_downloader.core.downloader import verify_mp4_integrity
        except Exception:
            verify_mp4_integrity = lambda p: os.path.getsize(p) > 1024 * 1024

        for root_d, dirs, files in os.walk(dest_dir):
            mp4_files = [
                f for f in files
                if f.lower().endswith(".mp4") and verify_mp4_integrity(os.path.join(root_d, f))
            ]
            part_files = [f for f in files if f.lower().endswith(".part")]

            rel_dir = os.path.relpath(root_d, dest_dir)
            parts = [] if rel_dir == "." else rel_dir.split(os.sep)

            # Si no tiene mp4 válidos, igual registrar la carpeta si es una subcarpeta de anime creada/incompleta
            if not mp4_files:
                if len(parts) >= 2 and (self.is_genre_folder_name(parts[0]) or parts[0] == "Anime General"):
                    if not dirs or part_files:
                        genre_name = parts[0]
                        series_folder = parts[1]
                        subfolder_name = parts[2] if len(parts) >= 3 else "Temporada 1"
                        franchise_dir = os.path.join(dest_dir, parts[0], parts[1])
                        canon_fran = self.extract_canonical_franchise(series_folder, dest_dir)
                        norm_fran = self._clean_string(canon_fran)
                        f_entry = franchise_map.setdefault(norm_fran, {
                            "franchise": series_folder,
                            "canonical_franchise": canon_fran,
                            "genre": genre_name,
                            "franchise_dir": franchise_dir,
                            "episode_count": 0,
                            "subfolders": {}
                        })
                        f_entry["subfolders"].setdefault(subfolder_name, {
                            "path": root_d,
                            "episodes": set(),
                            "episode_files": {},
                            "sample_title": series_folder
                        })
                continue

            if len(parts) >= 2 and (self.is_genre_folder_name(parts[0]) or parts[0] == "Anime General"):
                genre_name = parts[0]
                series_folder = parts[1]
                subfolder_name = parts[2] if len(parts) >= 3 else "Temporada 1"
                franchise_dir = os.path.join(dest_dir, parts[0], parts[1])
            elif len(parts) >= 1 and not (self.is_genre_folder_name(parts[0]) or parts[0] == "Anime General"):
                series_folder = parts[0]
                genre_name = self.detect_franchise_genre(series_folder)
                subfolder_name = parts[1] if len(parts) >= 2 else "Temporada 1"
                franchise_dir = os.path.join(dest_dir, parts[0])
            else:
                # Archivos sueltos en la raíz o directamente en carpeta de género
                sample_fname = mp4_files[0]
                raw_hint = re.split(r"\s*-\s*cap|\s+cap\s+", sample_fname, flags=re.I)[0]
                series_folder = self.extract_canonical_franchise(raw_hint, dest_dir)
                genre_name = parts[0] if (parts and self.is_genre_folder_name(parts[0])) else self.detect_franchise_genre(series_folder)
                subfolder_name = self.classify_subfolder(sample_fname)
                franchise_dir = root_d

            canon_fran = self.extract_canonical_franchise(series_folder, dest_dir)
            norm_fran = self._clean_string(canon_fran)

            f_entry = franchise_map.setdefault(norm_fran, {
                "franchise": series_folder,
                "canonical_franchise": canon_fran,
                "genre": genre_name,
                "franchise_dir": franchise_dir,
                "episode_count": 0,
                "subfolders": {}
            })

            sub_entry = f_entry["subfolders"].setdefault(subfolder_name, {
                "path": root_d,
                "episodes": set(),
                "episode_files": {},
                "sample_title": series_folder
            })

            for fname in mp4_files:
                ep_n = self.extract_episode_number_from_filename(fname) or 1
                sub_entry["episodes"].add(ep_n)
                sub_entry["episode_files"][ep_n] = os.path.join(root_d, fname)
                # Extraer título base del archivo antes de " - Cap XX"
                m_t = re.match(r"^(.+?)\s*-\s*Cap\s*\d+", fname, flags=re.I)
                if m_t:
                    sub_entry["sample_title"] = m_t.group(1).strip()

        for norm_fran, f_entry in sorted(franchise_map.items(), key=lambda x: x[1]["franchise"].lower()):
            total_f_eps = 0
            for sf_name, sf_data in f_entry["subfolders"].items():
                sorted_eps = sorted(sf_data["episodes"])
                sf_data["episodes"] = sorted_eps
                total_f_eps += len(sorted_eps)
            f_entry["episode_count"] = total_f_eps
            inventory["total_episodes"] += total_f_eps
            inventory["animes"].append(f_entry)

        inventory["total_animes"] = len(inventory["animes"])
        return inventory

    def check_missing_episodes(self, dest_dir, service, should_stop=None, log_callback=None):
        """
        Revisa todos los animes ya descargados en la carpeta contra JKAnime y TioAnime
        para verificar si tienen todos sus episodios descargados.
        Si faltan episodios en alguna temporada/película/OVA, devuelve la lista detallada
        de pendientes para sugerir su descarga inmediata.
        """
        def _log(msg):
            if log_callback:
                log_callback(msg)

        inventory = self.get_library_inventory(dest_dir, include_linked=True)
        pending_items = []

        if inventory["total_animes"] == 0:
            return inventory, pending_items, "📂 Tu carpeta de descargas tiene 0 animes actualmente."

        for anime_info in inventory["animes"]:
            if should_stop and should_stop():
                break

            fran_name = anime_info["canonical_franchise"]
            genre_name = anime_info["genre"]
            norm_fran = self._clean_string(fran_name)

            # Buscar información de la franquicia en memoria o en JKAnime / TioAnime
            known_slugs = self.memory.get("known_franchises", {}).get(norm_fran, {}).get("slugs", [])
            base_slug = known_slugs[0] if known_slugs else None

            search_results = service.search(fran_name)
            if not base_slug and search_results:
                base_slug = search_results[0]["slug"]

            online_franchise = []
            if base_slug:
                online_franchise = service.get_franchise(base_slug, fran_name)

            for sf_name, sf_data in anime_info["subfolders"].items():
                if should_stop and should_stop():
                    break

                local_eps = sf_data["episodes"]
                sample_title = sf_data.get("sample_title") or fran_name

                # Encontrar el item online que corresponde a esta subcarpeta (Temporada 1, 2, Películas, etc.)
                matched_online_item = None
                for o_item in online_franchise:
                    o_sub = o_item.get("subfolder") or self.classify_subfolder(o_item["title"], o_item.get("type", ""))
                    if o_sub == sf_name:
                        matched_online_item = o_item
                        break

                if not matched_online_item and search_results:
                    # Buscar por título de muestra si la subcarpeta no coincidió directamente
                    sub_search = service.search(sample_title)
                    if sub_search:
                        matched_online_item = sub_search[0]
                    else:
                        matched_online_item = search_results[0]

                if not matched_online_item:
                    continue

                online_eps = service.get_episodes(matched_online_item)
                missing_eps = [ep for ep in online_eps if ep not in local_eps]

                if missing_eps:
                    pending_entry = {
                        "franchise": fran_name,
                        "genre": genre_name,
                        "subfolder": sf_name,
                        "target_folder": sf_data["path"],
                        "anime_item": matched_online_item,
                        "downloaded_count": len(local_eps),
                        "total_count": len(online_eps),
                        "missing_episodes": missing_eps,
                    }
                    pending_items.append(pending_entry)
                    miss_preview = ", ".join(str(e) for e in missing_eps[:8])
                    if len(missing_eps) > 8:
                        miss_preview += "..."
                    _log(
                        f"⚠️ [Agente] Incompleto: '{fran_name}' ({sf_name}) tiene "
                        f"{len(local_eps)}/{len(online_eps)} cap(s). Faltan {len(missing_eps)} cap(s): [{miss_preview}]"
                    )
                else:
                    _log(
                        f"✔ [Agente] Completo: '{fran_name}' ({sf_name}) — {len(local_eps)}/{len(online_eps)} cap(s) al día."
                    )

        total_missing_eps = sum(len(x["missing_episodes"]) for x in pending_items)
        if pending_items:
            summary_msg = (
                f"🤖 Revisión completada: Tienes {inventory['total_animes']} anime(s) ({inventory['total_episodes']} capítulos) en tu carpeta.\n"
                f"⚠️ Detecté {len(pending_items)} temporada(s) con {total_missing_eps} capítulo(s) pendientes por descargar. "
                f"¡Te sugiero presionar '📥 Completar Pendientes ({total_missing_eps})' para descargarlos!"
            )
        else:
            summary_msg = (
                f"🤖 Revisión completada: Tienes {inventory['total_animes']} anime(s) ({inventory['total_episodes']} capítulos) "
                f"en tu carpeta y TODOS tienen sus episodios completos al 100%."
            )

        return inventory, pending_items, summary_msg

    # =========================================================================
    # INTERFAZ CONVERSACIONAL DEL AGENTE (RESPUESTA A CONSULTAS DEL USUARIO)
    # =========================================================================
    def get_recommendations(self, dest_dir, service, limit=5):
        """
        Analiza los géneros favoritos del usuario según los animes en su carpeta y memoria,
        y busca animes destacados de esos géneros que aún NO estén descargados.
        """
        inv = self.get_library_inventory(dest_dir)
        genre_counts = defaultdict(int)

        for a_info in inv["animes"]:
            g = a_info.get("genre", "Acción")
            if g and g != "Anime General":
                genre_counts[g] += a_info.get("episode_count", 1)

        for _, f_data in self.memory.get("known_franchises", {}).items():
            g = f_data.get("genre", "")
            if g and g != "Anime General":
                genre_counts[g] += 2

        if genre_counts:
            fav_genres = [g for g, _ in sorted(genre_counts.items(), key=lambda x: x[1], reverse=True)[:2]]
        else:
            fav_genres = ["Acción", "Fantasía"]

        recommendations = []
        seen_rec_fran = set()
        for fav_g in fav_genres:
            search_g = "Magia / Isekai" if "Isekai" in fav_g else fav_g
            cands = service.get_by_genre(search_g, limit=limit, agent=self, dest_dir=dest_dir, skip_existing=True)
            for c in cands:
                canon = self.extract_canonical_franchise(c["title"], dest_dir)
                norm_c = self._clean_string(canon)
                if norm_c not in seen_rec_fran:
                    seen_rec_fran.add(norm_c)
                    c["recommended_genre"] = fav_g
                    recommendations.append(c)
                    if len(recommendations) >= limit:
                        break
            if len(recommendations) >= limit:
                break

        if not recommendations:
            return "🤖 No pude obtener recomendaciones nuevas en este momento.", []

        fav_str = ", ".join(fav_genres)
        lines = [
            f"🤖 Basado en tus géneros favoritos ({fav_str}), te recomiendo estos {len(recommendations)} animes que aún NO tienes:"
        ]
        for idx, rec in enumerate(recommendations, 1):
            lines.append(f"   {idx}. [{rec['recommended_genre']}] {rec['title']} ({rec.get('source', 'JKAnime/TioAnime')})")
        lines.append("💡 Puedes buscarlos en la pestaña '🔍 Buscar Anime' o descargar ese género.")
        return "\n".join(lines), recommendations

    def discover_franchise_summary(self, anime_query, service, dest_dir=None):
        """
        Usa el servicio multi-fuente (JKAnime + TioAnime) para buscar todas las
        temporadas, películas, OVAs y especiales de un anime y reportar cuántos
        capítulos tiene cada uno y dónde se descargarán.
        """
        results = service.search(anime_query)
        if not results:
            return f"🤖 No encontré resultados para '{anime_query}' en JKAnime ni en TioAnime.", []

        base = results[0]
        franchise_items = service.get_franchise(base['slug'], base['title'])
        canonical = self.extract_canonical_franchise(base['title'], dest_dir)

        lines = [
            f"🤖 Encontré {len(franchise_items)} entrega(s) para la franquicia '{canonical}' (buscando en JKAnime + TioAnime):"
        ]
        total_eps = 0
        for idx, item in enumerate(franchise_items, 1):
            eps = service.get_episodes(item)
            item['episodes_list'] = eps
            total_eps += len(eps)
            sub = item.get('subfolder') or self.classify_subfolder(item['title'], item.get('type', ''))
            src = item.get('source', 'JKAnime + TioAnime')
            lines.append(
                f"   {idx}. [{sub}] {item['title']} ({item.get('type', 'TV')}) — {len(eps)} cap(s) [{src}]"
            )
        lines.append(f"📦 Total acumulado: {total_eps} capítulo(s) listos para descargar sin duplicados.")
        return "\n".join(lines), franchise_items

    def answer_user_query(self, query_text, dest_dir, service=None):
        """
        Responde preguntas o comandos en lenguaje natural del usuario sobre sus descargas,
        duplicados, organización o búsqueda de temporadas/películas/OVAs en JKAnime y TioAnime.
        """
        q = (query_text or "").strip()
        if not q:
            return "🤖 Escribe una consulta o comando (ej: 'buscar todo de Overlord', 'acomoda mis descargas', '¿qué animes tengo?')."

        q_lower = q.lower()

        # 0. Comando de recomendaciones según gustos
        if service and any(w in q_lower for w in ["recomienda", "recomendacion", "recomendación", "sugiere", "que ver", "qué ver"]):
            rec_txt, _ = self.get_recommendations(dest_dir, service)
            return rec_txt

        # 1. Comando directo para acomodar / organizar / limpiar
        if any(w in q_lower for w in ["acomoda", "organiza", "limpia", "ordenar", "ordena", "elimina duplicados"]):
            rep = self.scan_and_organize_directory(dest_dir, dry_run=False)
            mb = rep["bytes_saved"] / (1024 * 1024)
            return (
                f"🤖 He analizado y acomodado tu carpeta '{dest_dir}':\n"
                f"   • Archivos reubicados en su temporada: {rep['files_moved']}\n"
                f"   • Archivos duplicados eliminados: {rep['duplicates_removed']} ({mb:.1f} MB ahorrados)\n"
                f"   • Biblioteca actual: {rep['total_franchises']} franquicia(s) y {rep['total_episodes']} capítulo(s) únicos."
            )

        # 2. Comando para auditar / buscar repetidos sin borrar
        if any(w in q_lower for w in ["audita", "revisa", "hay repetidos", "hay duplicados", "buscar duplicados"]):
            rep = self.scan_and_organize_directory(dest_dir, dry_run=True)
            if rep["duplicates_removed"] == 0 and rep["files_moved"] == 0:
                return f"🤖 Revisé toda tu carpeta ({rep['total_franchises']} series, {rep['total_episodes']} capítulos) y está 100% ordenada y sin archivos repetidos."
            return (
                f"🤖 Auditoría completada: encontré {rep['duplicates_removed']} archivo(s) repetido(s) y "
                f"{rep['files_moved']} archivo(s) fuera de su carpeta ideal. Presiona '🧹 Acomodar y Eliminar Repetidos' para corregirlos."
            )

        # 3. Consultar inventario / qué animes hay descargados
        if any(w in q_lower for w in ["que animes tengo", "qué animes tengo", "inventario", "biblioteca", "lista", "descargados"]):
            if not os.path.exists(dest_dir):
                return "🤖 Aún no tienes animes descargados en la carpeta actual."
            series_summary = []
            for entry in sorted(os.listdir(dest_dir)):
                full_p = os.path.join(dest_dir, entry)
                if not os.path.isdir(full_p):
                    continue
                if self.is_genre_folder_name(entry) or entry == "Anime General":
                    for sub_entry in sorted(os.listdir(full_p)):
                        sub_full = os.path.join(full_p, sub_entry)
                        if os.path.isdir(sub_full):
                            cnt = sum(1 for r, _, fs in os.walk(sub_full) for f in fs if f.lower().endswith(".mp4"))
                            if cnt > 0:
                                series_summary.append(f"• [{entry}] {sub_entry} ({cnt} cap.)")
                else:
                    cnt = sum(1 for r, _, fs in os.walk(full_p) for f in fs if f.lower().endswith(".mp4"))
                    if cnt > 0:
                        series_summary.append(f"• {entry} ({cnt} cap.)")
            if not series_summary:
                return "🤖 Tu carpeta de descargas aún no contiene episodios (.mp4)."
            return f"🤖 Tienes {len(series_summary)} franquicia(s) en tu biblioteca:\n   " + "\n   ".join(series_summary[:15])

        # 4. Buscar temporadas, películas y OVAs en JKAnime + TioAnime si hay servicio activo
        cleaned_subject = re.sub(
            r"^(?:busca todo de|buscar todo de|temporadas de|peliculas de|películas de|ovas de|franquicia de|busca|buscar|donde se guardaria|dónde se guardaría|donde se guarda|dónde se guarda|donde va|dónde va|como clasifica|cómo clasifica|ya tengo|esta repetido|está repetido|clasifica)\s+",
            "", q.strip(" ?¿!¡."), flags=re.IGNORECASE
        ).strip(" ?¿!¡.")

        if service and any(w in q_lower for w in ["busca", "temporada", "pelicula", "película", "ova", "franquicia", "capitulos", "capítulos", "jkanime"]):
            summary_txt, _ = self.discover_franchise_summary(cleaned_subject, service, dest_dir)
            return summary_txt

        exists, canonical_name, ep_count = self.is_anime_already_downloaded(cleaned_subject, dest_dir)
        genre_folder = self.detect_franchise_genre(canonical_name)
        subfolder = self.classify_subfolder(cleaned_subject)
        status_str = (
            f"YA EXISTE en tu biblioteca con {ep_count} capítulo(s) descargados (el agente evitará duplicarlo)"
            if exists else "AÚN NO está descargado en tu carpeta"
        )
        return (
            f"🤖 Análisis del Agente para '{cleaned_subject}':\n"
            f"   • Carpeta de Género: {genre_folder}/\n"
            f"   • Franquicia Canónica: {canonical_name}/\n"
            f"   • Ruta Completa: {genre_folder} / {canonical_name} / {subfolder}/\n"
            f"   • Estado en Biblioteca: {status_str}."
        )
