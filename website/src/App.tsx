import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { SECTIONS } from "./lib/api";
import ArticleDetail from "./pages/ArticleDetail";
import CategoryPage from "./pages/CategoryPage";
import Home from "./pages/Home";
import VideoLibrary from "./pages/VideoLibrary";

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          {SECTIONS.map((sec) => (
            <Route
              key={sec.slug}
              path={`/${sec.slug}`}
              element={<CategoryPage section={sec} />}
            />
          ))}
          <Route path="/videos" element={<VideoLibrary />} />
          <Route path="/articles/:id" element={<ArticleDetail />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
