import os
import random
from datetime import date
from pathlib import Path

import requests
import streamlit as st
from dotenv import load_dotenv


API_URL = "https://api.themoviedb.org/3/discover/movie"
SEARCH_URL = "https://api.themoviedb.org/3/search/movie"
POSTER_BASE = "https://image.tmdb.org/t/p/w500"
TIMEOUT = 10

MOODS = {
    "😂 Хочу посмеяться": "35",
    "😱 Хочу страшное": "27|53",
    "❤️ Хочу романтику": "10749",
    "🚀 Хочу приключения": "12|28",
    "🤯 Хочу подумать": "18|9648|878",
    "😌 Что-нибудь лёгкое": "35|10751|16",
    "🕵️ Хочу детектив": "80|9648|53",
}
FAMILY = "👨‍👩‍👧 С семьёй"
COMPANIES = ["👤 Один / одна", "❤️ Вдвоём", FAMILY, "🎉 С друзьями"]
GENRE_NAMES = {
    12: "приключения",
    16: "мультфильм",
    18: "драма",
    27: "ужасы",
    28: "боевик",
    35: "комедия",
    53: "триллер",
    80: "криминал",
    878: "фантастика",
    9648: "детектив",
    10749: "мелодрама",
    10751: "семейный",
}
MIN_RATING, MAX_RATING = 5.0, 9.0
MIN_YEAR = 1980


def selected_genres(mood, company):
    return "10751|16" if company == FAMILY else MOODS[mood]


def request_movies(url, params):
    load_dotenv(Path(__file__).with_name(".env"))
    token = os.getenv("TMDB_TOKEN", "").strip()
    if not token:
        raise ValueError("Не найден TMDB_TOKEN в .env или Streamlit Secrets.")

    headers = {
        "Authorization": f"Bearer {token}",
        "accept": "application/json",
    }
    response = requests.get(url, headers=headers, params=params, timeout=TIMEOUT)
    response.raise_for_status()
    try:
        data = response.json()
    except ValueError:
        raise ValueError("TMDB вернул ответ, который не удалось прочитать как JSON.") from None

    results = data.get("results") if isinstance(data, dict) else None
    if not isinstance(results, list) or not all(isinstance(movie, dict) for movie in results):
        raise ValueError("В ответе TMDB отсутствует корректный список results.")
    return results, data


def search_title(query, year):
    params = {"query": query, "language": "ru-RU", "include_adult": "false"}
    if year:
        params["primary_release_year"] = year
    return request_movies(SEARCH_URL, params)


def get_movies(mood, company, min_rating, year_from, year_to=None):
    today = date.today()
    end_date = today if year_to is None else min(date(year_to, 12, 31), today)
    params = {
        "language": "ru-RU",
        "sort_by": "popularity.desc",
        "include_adult": "false",
        "with_genres": selected_genres(mood, company),
        "vote_average.gte": min_rating,
        "vote_count.gte": 200,
        "primary_release_date.gte": f"{year_from}-01-01",
        "primary_release_date.lte": end_date.isoformat(),
    }

    results, data = request_movies(API_URL, params)
    movies = random.sample(results, k=min(3, len(results)))
    return movies, data


def release_year(movie):
    year = (movie.get("release_date") or "")[:4]
    return int(year) if len(year) == 4 and year.isdecimal() else None


def why_it_matches(movie, mood, company, min_rating, year_from, year_to):
    genre_ids = movie.get("genre_ids") or []
    requested_ids = map(int, selected_genres(mood, company).split("|"))
    matched = [GENRE_NAMES[genre_id] for genre_id in requested_ids if genre_id in genre_ids]
    if company == FAMILY:
        reasons = ["Для семейного просмотра использован фильтр «семейный или мультфильм»"]
    else:
        reasons = [f"Настроение «{mood}» определило жанровый фильтр"]
    if matched:
        reasons.append(f"Совпавшие жанры TMDB — {', '.join(matched)}")

    rating = movie.get("vote_average")
    if rating is not None and rating >= min_rating:
        reasons.append(f"Рейтинг {rating:g} при минимуме {min_rating:g}")
    year = release_year(movie)
    if year is not None and year_from <= year <= year_to:
        reasons.append(f"Год выпуска {year} попадает в выбранный период")
    return ". ".join(reasons) + "."


def render_movie(movie, filters):
    poster_path = movie.get("poster_path")
    if poster_path:
        st.image(POSTER_BASE + poster_path, width="stretch")
    else:
        st.html('<div class="blank">Постер недоступен</div>')

    st.subheader(movie.get("title") or "Без названия")
    rating = movie.get("vote_average")
    rating_text = f"{rating:.1f}" if rating is not None else "нет оценки"
    year = release_year(movie)
    st.write(f"⭐ {rating_text} · {year if year is not None else 'год неизвестен'}")
    original_title = movie.get("original_title") or "не указано"
    st.caption(f"Оригинальное название — {original_title}")
    overview = movie.get("overview") or "Описание отсутствует."
    if len(overview) > 160:
        st.write(overview[:160].rsplit(" ", 1)[0] + "…")
        with st.expander("Полное описание"):
            st.write(overview)
    else:
        st.write(overview)
    if filters is None:
        return

    st.markdown("**Почему этот фильм подходит?**")
    st.write(why_it_matches(movie, *filters))


def randomize_filters():
    # Диапазоны внутри виджетов оставляют шанс получить достаточно фильмов.
    st.session_state.mood = random.choice(list(MOODS))
    st.session_state.company = random.choice(COMPANIES)
    st.session_state.min_rating = random.randint(int(MIN_RATING * 10), 75) / 10
    current_year = date.today().year
    recent_year = max(MIN_YEAR, current_year - 5)
    st.session_state.year_from = random.randint(MIN_YEAR, recent_year)
    st.session_state.year_to = random.randint(recent_year, current_year)


def show_header():
    st.html("""
    <style>
    .stMainBlockContainer{max-width:1120px;padding-top:3.8rem}
    .mast{position:relative;overflow:hidden;background:#163eb5;color:white;
      border-radius:20px;padding:clamp(22px,4vw,48px);isolation:isolate}
    .mast h1{color:white;font:900 clamp(34px,6vw,78px)/1 Arial,sans-serif;
      letter-spacing:-.065em;margin:12px 0;padding:0}
    .mast small{font:bold 12px monospace;letter-spacing:.13em}
    .strip{position:absolute;right:-2%;top:10%;width:41%;height:80%;
      transform:rotate(-13deg);background:#091947;padding:17px 9px;
      display:flex;gap:8px;z-index:-1}
    .strip:before,.strip:after{content:"";position:absolute;inset:5px 0 auto;height:6px;
      background:repeating-linear-gradient(90deg,transparent 0 8px,#aecbff 8px 18px)}
    .strip:after{top:auto;bottom:5px}
    .strip i{flex:1;background:radial-gradient(circle at 65% 32%,#ffda80 0 14%,transparent 15%),
      linear-gradient(150deg,transparent 58%,#132765 59%),
      linear-gradient(35deg,#254fcc 44%,transparent 45%),#ff8760}
    .strip i:nth-child(2){transform:scaleX(-1);filter:hue-rotate(35deg)}
    .blank{background:#e8eefb;color:#355085;display:grid;place-items:center;aspect-ratio:2/3;border-radius:12px}
    @media(max-width:720px){.strip{right:-19%;width:47%}.mast small{font-size:10px}}
    </style>
    <div class="mast"><small>КАТАЛОГ ФИЛЬМОВ</small><h1>Кадротека</h1>
    <div class="strip" aria-hidden="true"><i></i><i></i><i></i></div></div>
    """)


def title_form():
    with st.form("title_search", border=False):
        name, date_field, submit = st.columns([5, 2, 2], vertical_alignment="bottom")
        query = name.text_input("Название фильма", placeholder="Например, Интерстеллар").strip()
        year = date_field.text_input("Год выхода", placeholder="Любой", max_chars=4).strip()
        clicked = submit.form_submit_button("Найти", type="primary", width="stretch")
    if clicked and not query:
        st.warning("Введи название фильма.")
        return None
    if clicked and year and not (year.isascii() and year.isdigit() and len(year) == 4):
        st.warning("Укажи год четырьмя цифрами или оставь поле пустым.")
        return None
    return (query, year) if clicked else None


def selection_form():
    with st.container(border=True):
        a, b = st.columns(2)
        with a:
            mood = st.selectbox("Настроение", list(MOODS), key="mood")
            company = st.radio("Кто смотрит?", COMPANIES, horizontal=True, key="company")
            if company == FAMILY:
                st.caption("Для семьи ищем семейные фильмы и мультфильмы при любом настроении.")
        with b:
            min_rating = st.slider("Рейтинг от", MIN_RATING, MAX_RATING, 7.0, 0.1, key="min_rating")
            year = date.today().year
            start, end = st.columns(2)
            year_from = start.number_input("С года", MIN_YEAR, year, 2010, key="year_from")
            year_to = end.number_input("По год", MIN_YEAR, year, year, key="year_to")
        filters = (mood, company, min_rating, year_from, year_to)
        invalid_range = year_from > year_to
        if invalid_range:
            st.error("Начальный год не может быть позже конечного.")
        first, second = st.columns(2)
        search = first.button("Подобрать фильмы", type="primary", disabled=invalid_range, width="stretch")
        surprise = second.button("Случайные условия", on_click=randomize_filters, width="stretch")

    return filters if search or surprise else None


def load_results(mode, criteria):
    state = st.session_state
    state.pop(mode, None)
    state.limit = 6
    try:
        if mode == "title":
            movies, raw_data = search_title(*criteria)
        else:
            movies, raw_data = get_movies(*criteria)
    except requests.exceptions.HTTPError as error:
        status = error.response.status_code
        if status == 401:
            st.error("Ошибка 401. Проверь TMDB_TOKEN.")
        elif status == 429:
            st.error("Ошибка 429. Слишком много запросов. Попробуй позже.")
        else:
            st.error(f"API вернул ошибку HTTP {status}.")
    except requests.exceptions.Timeout:
        st.error("TMDB не ответил вовремя. Попробуй ещё раз.")
    except requests.exceptions.RequestException:
        st.error("Не удалось подключиться к TMDB. Проверь интернет и попробуй ещё раз.")
    except ValueError as error:
        st.error(str(error))
    else:
        state[mode] = (criteria, movies, raw_data)


def more():
    st.session_state.limit += 6


def main():
    st.set_page_config(page_title="Кадротека · Поиск фильмов", page_icon="🎞️", layout="wide")
    show_header()
    mode = st.segmented_control("Режим поиска", ["title", "discover"],
        format_func={"title": "По названию", "discover": "По настроению"}.get,
        default="title", required=True, label_visibility="collapsed")
    criteria = title_form() if mode == "title" else selection_form()
    if criteria:
        with st.spinner("Ищем фильмы…"):
            load_results(mode, criteria)

    if mode in st.session_state:
        applied, movies, raw = st.session_state[mode]
        filters = None if mode == "title" else applied
        if filters:
            st.header("Подборка на вечер")
            current = tuple(st.session_state[k] for k in ("mood","company","min_rating","year_from","year_to"))
            if current != filters:
                st.info("Показан предыдущий подбор. Нажми «Подобрать фильмы», чтобы применить фильтры.")
        else:
            query, year = applied
            st.text(f"Результаты для «{query}»" + (f" · {year}" if year else ""))
        if not movies:
            st.warning("Ничего не найдено. Проверь название или попробуй другие фильтры.")
        visible = movies[:st.session_state.limit]
        for offset in range(0, len(visible), 3):
            for col, movie in zip(st.columns(3), visible[offset:offset+3]):
                with col, st.container(border=True):
                    render_movie(movie, filters)
        if len(visible) < len(movies):
            st.button("Показать ещё", on_click=more, width="stretch")
        with st.expander("Исходный ответ TMDB · JSON"):
            st.json(raw)
    elif mode == "title" and not criteria:
        st.caption("Ищи на русском или на языке оригинала. Год поможет отличить ремейк от первой версии.")
    st.divider()
    st.caption("This product uses the TMDB API but is not endorsed or certified by TMDB.")


if __name__ == "__main__":
    main()
