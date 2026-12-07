# Pijush Creation — Hybrid Movie Recommendation System

An advanced, portfolio-ready movie recommender built with **Python, Pandas, scikit-learn and Streamlit**.

## Features

- Personalized recommendations for a selected user.
- Similar-movie search from a selected title.
- Hybrid ranking that combines content-based and collaborative signals.
- Adjustable content/collaborative weighting.
- Genre filtering and top-N recommendations.
- Dataset statistics and ratings exploration.
- Basic validation and handling of missing/invalid records.

## Project structure

```text
hybrid_movie_recommender/
├── app.py
├── recommender.py
├── requirements.txt
├── README.md
└── data/
    ├── movies.csv
    └── ratings.csv
```

## 1. Requirements

- Python 3.10 or newer
- pip
- Internet access only if you want to install packages or replace the demo data

## 2. Setup

Open a terminal in this project folder:

```bash
python -m venv .venv
```

Activate it:

**Windows**
```bash
.venv\\Scripts\\activate
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 3. Run the application

```bash
streamlit run app.py
```

Streamlit will print a local URL, usually `http://localhost:8501`. Open it in your browser.

## 4. Dataset format

`data/movies.csv` requires:
- `movieId`: unique numeric movie identifier
- `title`: movie title
- `genres`: genres separated by `|`

`data/ratings.csv` requires:
- `userId`: numeric user identifier
- `movieId`: movie identifier matching movies.csv
- `rating`: rating from 0.5 to 5.0
- `timestamp`: optional timestamp

The included compact dataset is **synthetic demo data**. It is useful for testing the workflow, not for making real-world quality claims.

## 5. Use the real MovieLens dataset (recommended)

For meaningful recommendations, replace the demo CSVs with the MovieLens `ml-latest-small` dataset from GroupLens:

https://grouplens.org/datasets/movielens/

Download and extract it. Copy `movies.csv` and `ratings.csv` into this project's `data/` folder, replacing the demo files. The MovieLens files already use the expected column names and `|`-separated genres. Keep the original dataset's terms and follow its license/usage conditions.

After replacing the files, restart Streamlit. If the app still shows old data, clear Streamlit's cache from the app menu or restart the process.

## 6. How the hybrid model works

### Content-based component
1. Movie genres are converted into TF-IDF vectors.
2. Cosine similarity measures genre overlap between movies.
3. A user profile is built from the movies that user rated, weighting ratings above/below 3 differently.

### Collaborative component
1. A user–movie rating matrix is created with Pandas `pivot_table`.
2. Pearson correlation estimates item-item relationships from co-rating patterns.
3. Ratings for unseen movies are estimated from the user's ratings and item correlations.

### Hybrid ranking
The user recommendation score blends normalized content similarity and predicted collaborative rating:

`hybrid_score = content_weight * content_score + (1 - content_weight) * collaborative_score`

The slider changes the balance. The default is 45% content and 55% collaborative.

## 7. Suggested advanced improvements

- Add user signup/login and collect real ratings.
- Add a movie metadata API for posters, cast and plot summaries.
- Add a proper train/test split and report RMSE, MAE, Precision@K and Recall@K.
- Use matrix factorization (SVD/ALS) for larger datasets.
- Add a database such as SQLite or PostgreSQL.
- Add model versioning and recommendation explanations.

## Troubleshooting

- **`ModuleNotFoundError`**: activate your virtual environment and run `pip install -r requirements.txt`.
- **Missing CSV**: check the exact path and spelling under `data/`.
- **No recommendations for a genre**: try `All`; the user may have already rated all movies in that genre.
- **Streamlit command not found**: run `python -m streamlit run app.py`.


## Full-movie player (authorized videos only)

The **Watch full movies** tab plays direct, embeddable video URLs that you are legally allowed to use, such as public-domain films or videos from a licensed source.

Add a `full_movie_url` column to `data/movies.csv`. Put a direct MP4 or HLS (`.m3u8`) stream URL in that column. The URL must be accessible to the browser and the host must permit embedded playback. A normal movie webpage or search-results URL may not work as a direct video source.

Use only public-domain films or videos you own, have permission to stream, or access through a provider that explicitly permits embedding. This project does not bypass subscriptions, DRM, or copyright restrictions.


## Hindi movie catalogue

This version includes a Hindi-language catalogue focused on horror and action movies.
The included user ratings are synthetic demonstration data, not real audience ratings.
The `language` column identifies the catalogue language. To keep the recommender focused,
the movie list contains only Hindi horror/action titles.

The optional `full_movie_url` column is left blank. Add only direct video URLs for films
that are public-domain, licensed for embedding, or that you own/have permission to stream.


## Per-movie Play buttons

The Movie library tab shows a **Play** button for every Hindi horror/action movie.
Selecting a title opens its player area. For playback, fill that movie's
`full_movie_url` cell in `data/movies.csv` with a direct video stream URL that you
own, have permission to stream, or that is public-domain/licensed for embedding.
Blank URLs show an explanatory message rather than pretending a movie can play.

## Deployment preparation

Run the app with Python 3.10+ using `app.py` as the Streamlit entrypoint and install `requirements.txt`. Configure `TMDB_API_KEY` in the host's Streamlit secrets manager or environment variables. Keep `.streamlit/secrets.toml` out of source control.
