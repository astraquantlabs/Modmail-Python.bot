import { Github, MessageCircle, Globe, ShieldCheck, FileText, BookOpen } from "lucide-react";

type SiteFooterProps = {
  cloudflareHosted?: boolean;
};

export function SiteFooter({ cloudflareHosted = false }: SiteFooterProps) {
  return (
    <footer className="site-footer">
      <div className="footer-main">
        <div className="footer-brand">
          <span className="brand-mark">P</span>
          <div>
            <strong>Programming Bot</strong>
            <p>Tools for better-run programming communities.</p>
          </div>
        </div>
        <nav aria-label="Project links" className="footer-links">
          <a href="https://github.com/astraquantlabs/Modmail-Python.bot" target="_blank" rel="noreferrer"><Github size={16} /> GitHub</a>
          <a href="https://discord.gg/P8jVhGmsnb" target="_blank" rel="noreferrer"><MessageCircle size={16} /> Support server</a>
          <a href="https://python.discordserver.workers.dev/" target="_blank" rel="noreferrer"><Globe size={16} /> Python web</a>
        </nav>
        <nav aria-label="Legal links" className="footer-links">
          <a href="/rules"><BookOpen size={16} /> Rules</a>
          <a href="/terms"><FileText size={16} /> Terms</a>
          <a href="/legal"><FileText size={16} /> Legal</a>
          <a href="/legal/privacy"><ShieldCheck size={16} /> Privacy</a>
        </nav>
      </div>
      <div className="footer-bottom">
        <span>© {new Date().getFullYear()} Programming Bot contributors. Open source under the MIT License.</span>
        <span className="ai-helper-credit">AI helpers: ChatGPT (OpenAI) · Claude (Anthropic)</span>
        {cloudflareHosted && (
          <span className="hosting-credit" data-footer-credit="cloudflare">Powered by Cloudflare</span>
        )}
      </div>
    </footer>
  );
}