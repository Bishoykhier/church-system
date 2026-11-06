import styles from "./Arch.module.css";

type ArchProps = {
  title: string;
  lead?: string;
  tall?: boolean;
  drawOnLoad?: boolean;
};

/** A monastery doorway holding the screen's title. It's the one bold element on each screen. */
export function Arch({ title, lead, tall = false, drawOnLoad = false }: ArchProps) {
  const crown = tall ? 70 : 34;
  const height = tall ? 200 : 100;
  const outline = `M10 ${height} V${crown} A190 ${crown - 8} 0 0 1 390 ${crown} V${height}`;
  const band = `M20 ${height} V${crown} A180 ${crown - 16} 0 0 1 380 ${crown} V${height}`;
  return (
    <header className={`${styles.arch} ${tall ? styles.tall : styles.short}`}>
      <svg
        className={styles.art}
        viewBox={`0 0 400 ${height}`}
        preserveAspectRatio="none"
        aria-hidden="true"
        focusable="false"
      >
        <path
          d={`M0 ${height} V${crown} A200 ${crown} 0 0 1 400 ${crown} V${height} Z`}
          className={styles.fill}
        />
        <path d={outline} className={`${styles.gold} ${drawOnLoad ? styles.draw : ""}`} />
        <path d={band} className={styles.band} />
      </svg>
      <div className={styles.content}>
        {/* A placeholder for the priest to approve, not a final religious symbol. */}
        <svg className={styles.cross} viewBox="0 0 24 24" aria-hidden="true" focusable="false">
          <path d="M12 2 V22 M2 12 H22 M9.5 3.5 L12 6 L14.5 3.5 M9.5 20.5 L12 18 L14.5 20.5 M3.5 9.5 L6 12 L3.5 14.5 M20.5 9.5 L18 12 L20.5 14.5" />
        </svg>
        <h1 className={styles.title}>{title}</h1>
        {lead ? <p className={styles.lead}>{lead}</p> : null}
      </div>
    </header>
  );
}
