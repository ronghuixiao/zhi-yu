/**
 * PostCSS 配置
 *
 * PostCSS 是什么？
 * CSS 的处理工具，Tailwind 依赖它来工作。
 * 你不需要关心这个文件的内容，它只是告诉 Node.js "用 Tailwind 插件处理 CSS"
 */

module.exports = {
  plugins: {
    tailwindcss: {},
    autoprefixer: {},
  },
};
