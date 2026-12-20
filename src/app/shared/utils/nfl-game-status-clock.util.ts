import { inject, NgZone, type Signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { nflGameStatusClock$ } from './countdown-clock.util';

/** Scope the shared wall-clock subscription to the consumer's lifetime without blocking Angular stability. */
export function createNflGameStatusClockSignal(): Signal<Date> {
  return inject(NgZone).runOutsideAngular(() =>
    toSignal(nflGameStatusClock$, { initialValue: new Date() })
  );
}
