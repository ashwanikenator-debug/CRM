<template>
  <section class="flex h-full flex-col justify-center gap-4 p-8" data-softtrix-unified-member-route>
    <h2 class="text-2xl font-semibold">{{ destination.endsWith('#new') ? 'Add new user' : 'CRM users and account status' }}</h2>
    <template v-if="isAdmin()"><p>Opening the current user-management screen…</p><a :href="destination" class="underline">Continue to {{ destination.endsWith('#new') ? 'the name, email and password form' : 'the current user list' }}</a></template>
    <p v-else>User management requires a CRM administrator.</p>
  </section>
</template>
<script setup>
import { watch } from 'vue'
import { usersStore } from '@/stores/users'
const { isAdmin } = usersStore()
const destination='__SOFTTRIX_MEMBER_ROUTE__'
// Navigation follows the user's explicit Settings selection. No background reload.
watch(()=>isAdmin(),allowed=>{if(allowed)window.location.assign(destination)},{immediate:true})
</script>
