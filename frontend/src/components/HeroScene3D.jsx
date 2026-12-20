export default function HeroScene3D({ children, className = '', ...props }) {
  const updateTilt = (event) => {
    const prefersStaticMotion =
      typeof window.matchMedia !== 'function' ||
      window.matchMedia(
        '(prefers-reduced-motion: reduce), (max-width: 820px), (hover: none)'
      ).matches;
    if (
      event.pointerType !== 'mouse' ||
      prefersStaticMotion
    ) {
      return;
    }

    const bounds = event.currentTarget.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const horizontal = (event.clientX - bounds.left) / bounds.width - 0.5;
    const vertical = (event.clientY - bounds.top) / bounds.height - 0.5;
    event.currentTarget.style.setProperty(
      '--hero-rotate-y',
      `${-11 + horizontal * 12}deg`
    );
    event.currentTarget.style.setProperty(
      '--hero-rotate-x',
      `${4 - vertical * 10}deg`
    );
  };

  const resetTilt = (event) => {
    event.currentTarget.style.removeProperty('--hero-rotate-x');
    event.currentTarget.style.removeProperty('--hero-rotate-y');
  };

  return (
    <div
      {...props}
      className={className}
      onPointerMove={updateTilt}
      onPointerLeave={resetTilt}
      onPointerCancel={resetTilt}
    >
      {children}
    </div>
  );
}