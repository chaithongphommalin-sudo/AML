# Put AML Adverse News Check online (free, about 10 minutes)

The app runs on **Render** (free plan) and you open it from any browser with a user name and password.

## 1. Put the code on GitHub (private)
*Skip this if Claude already created the repository for you.*

1. Sign in at https://github.com (create a free account if needed).
2. Click **+** (top right) → **New repository**. Name: `aml-news-check`. Choose **Private**. Click **Create repository**.
3. On the next page click **uploading an existing file**. Unzip `aml-news-check.zip` on your computer, open the folder, select **everything inside it** (including the `config`, `screener`, `static`, `templates` folders and `render.yaml`) and drag it into the page. Click **Commit changes**.

## 2. Start it on Render
1. Go to https://render.com and click **Get Started**. Sign up **with GitHub** and allow Render to see the `aml-news-check` repository.
2. In the Render dashboard click **New** → **Blueprint**. Pick the `aml-news-check` repository. Render reads `render.yaml` and shows a web service called `aml-news-check` on the **Free** plan.
3. It asks for **APP_PASSWORD**. Type a strong password only you know. (The user name is `aml`.)
4. Click **Apply** / **Deploy**. The first build takes 3 to 5 minutes.
5. When it says **Live**, open the address shown, like `https://aml-news-check-xxxx.onrender.com`. Log in with `aml` and your password. Bookmark it.

## Good to know about the free plan
* After 15 minutes without use the app goes to sleep. The next visit takes about 1 minute to wake up, then it is fast.
* "Recent searches" are cleared when the app sleeps or restarts. **Download the Excel file** for anything you need to keep.
* 750 free hours a month, which is more than enough for one person.
* Search engines are sometimes stricter with requests from cloud servers. If you see "Some sources did not answer", wait a few minutes and search again.
* Customer names are sent to Render's servers and to the search engines. Check this fits your company's data policy.
* To change the password: Render dashboard → aml-news-check → **Environment** → edit `APP_PASSWORD` → Save (it restarts).
