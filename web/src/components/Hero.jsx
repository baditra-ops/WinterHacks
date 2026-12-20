import Aurora from './Aurora';
import SnowfallCanvas from './SnowfallCanvas';
import SplitText from './SplitText';

export default function Hero({ seatedCount, totalFamilies, seatedFamilies }) {
  const scrollToPlanner = () => {
    document.getElementById('planner')?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <header className="hero">
      <div className="hero-bg">
        <Aurora
          colorStops={['#08142e', '#142c5c', '#d89b38', '#0a1530']}
          amplitude={0.85}
          blend={0.55}
          speed={0.45}
        />
      </div>
      <SnowfallCanvas />

      <div className="hero-chrome">
        <div className="brand">
          <svg viewBox="0 0 40 40" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
            <circle cx="20" cy="20" r="18.5" stroke="#f4c45f" strokeWidth="1.4" />
            <path d="M20 7 L23 17 L33 20 L23 23 L20 33 L17 23 L7 20 L17 17 Z" fill="#f6f1e7" />
          </svg>
          <div>
            <div className="brand-name">Shaadi Seating</div>
            <div className="brand-sub">Winter night reception</div>
          </div>
        </div>

        <div className="top-actions">
          <a className="hairline-btn" href="#planner">
            Floor plan
          </a>
          <div className="counter-badge" title="Seated guests">
            {seatedCount}
          </div>
        </div>
      </div>

      <div className="hero-main">
        <div className="hero-copy">
          <SplitText
            text="Seating, settled for a winter night"
            tag="h1"
            className="hero-headline"
            splitType="words"
            delay={45}
            duration={0.9}
            textAlign="left"
          />
          <p className="hero-lead">
            Every family stays together, elders receive warm tables near the hearth,
            wheelchair spaces are respected, and late RSVPs glide into place with minimal disruption.
          </p>

          <div className="hero-steps" aria-label="How it works">
            <div className="hero-step">
              <div className="hero-step-num">1. Sample or CSV</div>
              <div className="hero-step-title">Load sample guests</div>
              <div className="hero-step-desc">Start with 400 sample guests or upload your CSV</div>
            </div>
            <div className="hero-step">
              <div className="hero-step-num">2. Constraint solver</div>
              <div className="hero-step-title">Solve seating</div>
              <div className="hero-step-desc">Seats wheelchair, conflict, and elderly families first</div>
            </div>
            <div className="hero-step">
              <div className="hero-step-num">3. Minimal disruption</div>
              <div className="hero-step-title">Late RSVP</div>
              <div className="hero-step-desc">Places late arrivals with at most 1–2 table moves</div>
            </div>
          </div>
        </div>

        <div className="hero-aside">
          <div className="hero-cap">
            <span>
              Families seated
              <br />
              in the reception hall
            </span>
            <b>
              {seatedFamilies}
              <i />
              <em>{totalFamilies}</em>
            </b>
          </div>

          <div className="hero-rules">
            <div className="hero-rules-label">Seating rules</div>
            <p>
              Capacity and wheelchair limits are never exceeded. Keep-apart families
              are separated in both directions.
            </p>
          </div>
        </div>
      </div>

      <button
        type="button"
        className="scroll-cue"
        onClick={scrollToPlanner}
        aria-label="Scroll to seating planner"
      />
    </header>
  );
}
