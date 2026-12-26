import { TestBed } from '@angular/core/testing';

import { PlayerDetailDialogService } from '../../services/player-detail-dialog.service';
import { PlayerIdentityComponent } from './player-identity';

describe('PlayerIdentityComponent styling', () => {
  it('styles the identity button instead of rendering a default button', () => {
    TestBed.configureTestingModule({
      imports: [PlayerIdentityComponent],
      providers: [{ provide: PlayerDetailDialogService, useValue: {} }]
    });
    const fixture = TestBed.createComponent(PlayerIdentityComponent);
    fixture.componentInstance.reference = { ID: 'x1', Name: 'Test Player', Position: 'WR', Picture: null };
    fixture.detectChanges();

    const button: HTMLButtonElement = fixture.nativeElement.querySelector('button.player-identity');
    expect(button).not.toBeNull();
    const style = getComputedStyle(button);
    expect(['grid', 'flex']).toContain(style.display);
    expect(style.borderTopWidth).toBe('0px');
  });
});
