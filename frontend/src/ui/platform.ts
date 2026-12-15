export type FormFactor = 'desktop' | 'tablet' | 'phone';

interface Platform { os?: string; form?: string }

const FORMS: readonly FormFactor[] = ['desktop', 'tablet', 'phone'];

export function formFactor(): FormFactor | null {
  const got = (window as unknown as { __FORM_PLATFORM__?: Platform }).__FORM_PLATFORM__;
  return got && FORMS.includes(got.form as FormFactor) ? (got.form as FormFactor) : null;
}

function apply(): void {
  const now = formFactor();
  const root = document.documentElement;
  for (const f of FORMS) {
    const want = f === now;
    if (root.classList.contains(`fs-form-${f}`) !== want) root.classList.toggle(`fs-form-${f}`, want);
  }
}

export function startPlatform(): void {
  apply();
  window.addEventListener('form-platform', apply);
}
