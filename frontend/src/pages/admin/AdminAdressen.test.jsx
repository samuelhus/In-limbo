import React, { act } from 'react';
import { createRoot } from 'react-dom/client';
import { AdminAddressModal } from './AdminAdressen';

jest.mock('react-i18next', () => ({
  useTranslation: () => ({ t: (key) => key }),
}));

jest.mock('@/lib/api', () => ({
  api: {},
  formatApiError: (error) => error?.message || 'error',
}), { virtual: true });

global.IS_REACT_ACT_ENVIRONMENT = true;

const editor = {
  id: 'adres-1',
  name: 'Testnaam',
  address: 'Straat 1\n1000 Brussel',
  attention: 'Contactpersoon',
  abbreviation: 'TN',
};

describe('AdminAddressModal Enter-navigatie', () => {
  let container;
  let root;
  let onSave;
  let onClose;

  beforeEach(() => {
    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);
    onSave = jest.fn();
    onClose = jest.fn();
    act(() => {
      root.render(
        <AdminAddressModal
          editor={editor}
          busy={false}
          onSave={onSave}
          onClose={onClose}
        />
      );
    });
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  const field = (id) => document.getElementById(id);

  const pressEnter = async (element, shiftKey = false) => {
    const event = new KeyboardEvent('keydown', {
      key: 'Enter',
      shiftKey,
      bubbles: true,
      cancelable: true,
    });
    await act(async () => {
      element.dispatchEvent(event);
    });
    return event;
  };

  it('gaat met Enter door de velden en slaat in het adresveld op', async () => {
    const name = field('admin-address-name');
    name.focus();

    const nameEvent = await pressEnter(name);
    expect(nameEvent.defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(field('admin-address-attention'));
    expect(onSave).not.toHaveBeenCalled();

    await pressEnter(field('admin-address-attention'));
    expect(document.activeElement).toBe(field('admin-address-abbreviation'));

    await pressEnter(field('admin-address-abbreviation'));
    expect(document.activeElement).toBe(field('admin-address-address'));

    await pressEnter(field('admin-address-address'));
    expect(onSave).toHaveBeenCalledTimes(1);
    expect(onSave).toHaveBeenCalledWith({
      name: editor.name,
      address: editor.address,
      attention: editor.attention,
      abbreviation: editor.abbreviation,
    });
  });

  it('laat Shift+Enter in het adresveld vrij voor een nieuwe regel', async () => {
    const address = field('admin-address-address');
    address.focus();

    const event = await pressEnter(address, true);

    expect(event.defaultPrevented).toBe(false);
    expect(document.activeElement).toBe(address);
    expect(onSave).not.toHaveBeenCalled();
  });
});
