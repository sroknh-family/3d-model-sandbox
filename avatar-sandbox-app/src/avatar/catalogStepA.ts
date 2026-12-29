import type { AvatarItemDef } from './types'

export const STEP_A_ITEMS: AvatarItemDef[] = [
  {
    id: 'base_human_form',
    name: 'Human Form · Classic',
    nameKm: 'មនុស្ស · ក្លាសិក',
    slot: 'base',
    form: 'human-form',
    file: '/avatars/bases/base_human_form.glb',
    preview: '/avatars/previews/base_human_form.png',
    price: 0,
    isFree: true,
    isActive: true,
  },
  {
    id: 'base_human_form_soft',
    name: 'Human Form · Soft',
    nameKm: 'មនុស្ស · សុភាព',
    slot: 'base',
    form: 'human-form',
    file: '/avatars/bases/base_human_form_soft.glb',
    preview: '/avatars/previews/base_human_form_soft.png',
    price: 0,
    isFree: true,
    isActive: true,
  },
  {
    id: 'shirt_form_school',
    name: 'School Shirt',
    nameKm: 'អាវសិស្ស',
    slot: 'shirt',
    form: 'human-form',
    file: '/avatars/clothes/shirt_form_school.glb',
    price: 0,
    isFree: true,
    isActive: true,
    hides: ['region_torso', 'region_upper_arms'],
    tintable: true,
  },
  {
    id: 'pants_form_trousers',
    name: 'Tailored Trousers',
    nameKm: 'ខោជើងវែង',
    slot: 'pants',
    form: 'human-form',
    file: '/avatars/clothes/pants_form_trousers.glb',
    price: 0,
    isFree: true,
    isActive: true,
    hides: ['region_pelvis', 'region_thighs', 'region_shins'],
    tintable: true,
  },
]

export function getItemById(id: string): AvatarItemDef | undefined {
  return STEP_A_ITEMS.find(item => item.id === id)
}
