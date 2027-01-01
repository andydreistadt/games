# Games

Small games, free to play in a browser: **<https://andydreistadt.github.io/games/>**

This repo holds the site's own pages and the script that puts games on it. Each game's source is in a repo of its own, which builds the game and publishes it here.

## How it works

- `site/` is the front page, the page every game gets, and the list of games. Merging to `main` publishes it.
- `publish/` is the action a game's own build uses to put itself on the site. It replaces that game's folder and nothing else.
- The `gh-pages` branch is what's served. It's always a single commit, so don't edit it by hand.

## Add a game

1. Add its folder's name to `site/games.json`.
2. Give the game's repo a deploy key with write access to this one.
3. In the game's build, make a folder with the web version in `play/`, a picture, and a `game.json`, then publish it:

```yaml
- uses: andydreistadt/games/publish@main
  with:
    game: my-game
    folder: build/site
    deploy_key: ${{ secrets.GAMES_DEPLOY_KEY }}
```

`game.json` has `name`, `line`, `picture` and `play`, and can have `version`, `code`, `date`, `changelog` and `app`.

## Test it

`python -m unittest discover -s tests` runs the tests. They need Git and Chrome.
