from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class HybridMovieRecommender:
    """Hybrid recommender combining genre-content similarity and item-item CF."""

    def __init__(self, movies: pd.DataFrame, ratings: pd.DataFrame,
                 content_weight: float = 0.45):
        self.movies = movies.copy()
        self.ratings = ratings.copy()
        self.content_weight = float(content_weight)
        self._validate()
        self._prepare_content()
        self._prepare_collaborative()

    def _validate(self):
        required_movies = {"movieId", "title", "genres"}
        required_ratings = {"userId", "movieId", "rating"}
        if not required_movies.issubset(self.movies.columns):
            raise ValueError(f"movies.csv must contain: {sorted(required_movies)}")
        if not required_ratings.issubset(self.ratings.columns):
            raise ValueError(f"ratings.csv must contain: {sorted(required_ratings)}")
        self.movies["movieId"] = pd.to_numeric(self.movies["movieId"], errors="coerce")
        self.ratings["movieId"] = pd.to_numeric(self.ratings["movieId"], errors="coerce")
        self.ratings["userId"] = pd.to_numeric(self.ratings["userId"], errors="coerce")
        self.ratings["rating"] = pd.to_numeric(self.ratings["rating"], errors="coerce")
        self.movies = self.movies.dropna(subset=["movieId", "title"]).drop_duplicates("movieId")
        self.ratings = self.ratings.dropna(subset=["userId", "movieId", "rating"])
        self.ratings = self.ratings[self.ratings["movieId"].isin(self.movies["movieId"])]
        self.ratings = self.ratings[self.ratings["rating"].between(0.5, 5.0)]
        if self.movies.empty or self.ratings.empty:
            raise ValueError("The dataset has no usable movies or ratings.")

    def _prepare_content(self):
        self.movies["genres"] = self.movies["genres"].fillna("").replace("(no genres listed)", "")
        # Treat pipe-separated genres as readable terms.
        self.movies["content"] = self.movies["genres"].str.replace("|", " ", regex=False)
        self.vectorizer = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b")
        self.content_matrix = self.vectorizer.fit_transform(self.movies["content"])
        self.content_similarity = cosine_similarity(self.content_matrix)
        self.movie_ids = self.movies["movieId"].tolist()
        self.id_to_idx = {mid: idx for idx, mid in enumerate(self.movie_ids)}

    def _prepare_collaborative(self):
        self.user_item = self.ratings.pivot_table(
            index="userId", columns="movieId", values="rating", aggfunc="mean"
        )
        self.item_similarity = self.user_item.corr(method="pearson", min_periods=2).fillna(0)
        # Align item similarity to the movie catalogue, including unrated items.
        self.item_similarity = self.item_similarity.reindex(
            index=self.movie_ids, columns=self.movie_ids
        ).fillna(0)
        self.global_mean = float(self.ratings["rating"].mean())
        self.user_means = self.user_item.mean(axis=1)

    def available_users(self):
        return sorted(self.user_item.index.tolist())

    def available_genres(self):
        genres = set()
        for value in self.movies["genres"].fillna(""):
            genres.update(g for g in value.split("|") if g and g != "(no genres listed)")
        return sorted(genres)

    def _content_scores_for_user(self, user_id: int) -> np.ndarray:
        user_ratings = self.user_item.loc[user_id].dropna()
        if user_ratings.empty:
            return np.zeros(len(self.movies))
        # Weight liked movies more strongly; ratings below 3 have negative preference.
        centered = user_ratings - 3.0
        profile = np.zeros(len(self.movies), dtype=float)
        for mid, weight in centered.items():
            idx = self.id_to_idx.get(mid)
            if idx is not None:
                profile += self.content_similarity[idx] * float(weight)
        norm = np.linalg.norm(profile)
        return profile / norm if norm else np.zeros(len(self.movies))

    def _cf_predictions_for_user(self, user_id: int) -> np.ndarray:
        user_ratings = self.user_item.loc[user_id].dropna()
        user_mean = float(user_ratings.mean()) if not user_ratings.empty else self.global_mean
        predictions = np.full(len(self.movies), user_mean, dtype=float)
        if user_ratings.empty:
            return predictions
        rated_ids = user_ratings.index.tolist()
        for idx, target_id in enumerate(self.movie_ids):
            if target_id in rated_ids:
                predictions[idx] = float(user_ratings[target_id])
                continue
            sims = self.item_similarity.loc[target_id, rated_ids].to_numpy(dtype=float)
            values = user_ratings.to_numpy(dtype=float) - user_mean
            denom = np.abs(sims).sum()
            if denom > 1e-8:
                predictions[idx] = user_mean + float(np.dot(sims, values) / denom)
        return np.clip(predictions, 0.5, 5.0)

    def recommend_for_user(self, user_id: int, n: int = 10,
                           genre: str | None = None) -> pd.DataFrame:
        if user_id not in self.user_item.index:
            raise ValueError(f"Unknown user ID: {user_id}")
        content = self._content_scores_for_user(user_id)
        cf = self._cf_predictions_for_user(user_id)
        # Map content similarity to [0, 1], CF ratings to [0, 1].
        content_norm = (content + 1.0) / 2.0
        cf_norm = (cf - 0.5) / 4.5
        hybrid = self.content_weight * content_norm + (1 - self.content_weight) * cf_norm

        seen = set(self.user_item.loc[user_id].dropna().index)
        result = self.movies[["movieId", "title", "genres"]].copy()
        result["content_score"] = content_norm
        result["predicted_rating"] = cf
        result["hybrid_score"] = hybrid
        result = result[~result["movieId"].isin(seen)]
        if genre and genre != "All":
            result = result[result["genres"].str.contains(
                rf"(^|\|){genre}(\||$)", regex=True, na=False
            )]
        return result.sort_values("hybrid_score", ascending=False).head(n).reset_index(drop=True)

    def similar_movies(self, movie_id: int, n: int = 10) -> pd.DataFrame:
        if movie_id not in self.id_to_idx:
            raise ValueError(f"Unknown movie ID: {movie_id}")
        idx = self.id_to_idx[movie_id]
        content = self.content_similarity[idx]
        cf = self.item_similarity.loc[movie_id].reindex(self.movie_ids).fillna(0).to_numpy()
        # Blend content similarity and collaborative item correlation.
        cf_norm = (cf + 1.0) / 2.0
        hybrid = self.content_weight * content + (1 - self.content_weight) * cf_norm
        result = self.movies[["movieId", "title", "genres"]].copy()
        result["content_score"] = content
        result["collaborative_score"] = cf
        result["hybrid_score"] = hybrid
        result = result[result["movieId"] != movie_id]
        return result.sort_values("hybrid_score", ascending=False).head(n).reset_index(drop=True)

    def dataset_stats(self) -> dict:
        return {
            "movies": int(self.movies["movieId"].nunique()),
            "users": int(self.ratings["userId"].nunique()),
            "ratings": int(len(self.ratings)),
            "mean_rating": float(self.ratings["rating"].mean()),
            "sparsity": float(1 - len(self.ratings) /
                              (self.movies["movieId"].nunique() *
                               self.ratings["userId"].nunique()))
        }
